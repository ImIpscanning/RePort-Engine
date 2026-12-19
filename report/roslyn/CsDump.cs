// RePort Engine C# frontend helper (V5 §8). Parses and binds C# with Roslyn (the compiler that ships in the .NET SDK)
// and prints the syntax tree as JSON, every node annotated with the semantic model: types, converted types and
// conversions, resolved symbols (overload resolution included), constant values, declared symbols.
//   dotnet CsDump.dll <source.cs> <ref-assembly-dir>            -> JSON on stdout
//   dotnet CsDump.dll --cover <source.cs> <ref-assembly-dir>    -> statement-instrumented source on stdout (coverage)
// It never executes the analysed program. Built on demand by report/csfront.py into output/ (gitignored).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

static class CsDump
{
    static SemanticModel model;
    static Utf8JsonWriter w;
    static readonly Dictionary<ISymbol, int> symIds = new Dictionary<ISymbol, int>(SymbolEqualityComparer.Default);
    static readonly List<ISymbol> symList = new List<ISymbol>();
    static readonly Dictionary<string, ITypeSymbol> types = new Dictionary<string, ITypeSymbol>();
    static readonly Dictionary<Type, PropertyInfo[]> props = new Dictionary<Type, PropertyInfo[]>();

    static int Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        bool cover = args[0] == "--cover";
        if (cover) args = args.Skip(1).ToArray();
        var text = File.ReadAllText(args[0]);
        var tree = CSharpSyntaxTree.ParseText(text, new CSharpParseOptions(LanguageVersion.Latest), path: args[0]);
        if (cover) { Console.Write(Cover(tree)); return 0; }
        var refs = Directory.GetFiles(args[1], "*.dll").Select(p => MetadataReference.CreateFromFile(p));
        var comp = CSharpCompilation.Create("report_cs", new[] { tree }, refs,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, allowUnsafe: true));
        model = comp.GetSemanticModel(tree);
        var stream = new MemoryStream();
        w = new Utf8JsonWriter(stream);
        w.WriteStartObject();
        w.WritePropertyName("diags");
        w.WriteStartArray();
        foreach (var d in comp.GetDiagnostics().Where(d => d.Severity >= DiagnosticSeverity.Warning))
        {
            w.WriteStartObject();
            w.WriteString("level", d.Severity == DiagnosticSeverity.Error ? "error" : "warning");
            w.WriteNumber("line", d.Location.GetLineSpan().StartLinePosition.Line + 1);
            w.WriteString("msg", d.Id + ": " + d.GetMessage(CultureInfo.InvariantCulture));
            w.WriteEndObject();
        }
        w.WriteEndArray();
        w.WritePropertyName("root");
        Node(tree.GetRoot());
        // symbols and types are discovered while walking and while describing each other: write them in rounds
        // (syms0/types0, syms1/types1, ...) until nothing new appears; the reader concatenates the rounds
        int written = 0, round = 0;
        var done = new HashSet<string>();
        while (written < symList.Count || types.Keys.Any(k => !done.Contains(k)))
        {
            w.WritePropertyName("syms" + round);
            w.WriteStartArray();
            for (; written < symList.Count; written++) Sym(symList[written]);
            w.WriteEndArray();
            w.WritePropertyName("types" + round);
            w.WriteStartObject();
            foreach (var k in types.Keys.Where(k => !done.Contains(k)).ToList()) { done.Add(k); w.WritePropertyName(k); TypeInfoJson(types[k]); }
            w.WriteEndObject();
            round++;
        }
        w.WriteEndObject();
        w.Flush();
        var o = Console.OpenStandardOutput();
        stream.WriteTo(o);
        o.Flush();
        return 0;
    }

    static string T(ITypeSymbol t)
    {
        if (t == null) return null;
        var s = t.ToDisplayString();
        if (!types.ContainsKey(s)) types[s] = t;
        return s;
    }

    static int S(ISymbol s)
    {
        if (symIds.TryGetValue(s, out var id)) return id;
        id = symList.Count; symIds[s] = id; symList.Add(s);
        return id;
    }

    static PropertyInfo[] Props(Type t)
    {
        if (props.TryGetValue(t, out var p)) return p;
        p = t.GetProperties(BindingFlags.Public | BindingFlags.Instance)
            .Where(x => x.Name != "Parent" && x.Name != "ParentTrivia" && x.GetIndexParameters().Length == 0 &&
                        x.GetCustomAttribute<ObsoleteAttribute>() == null &&
                        (typeof(SyntaxNode).IsAssignableFrom(x.PropertyType) || x.PropertyType == typeof(SyntaxToken) ||
                         x.PropertyType == typeof(SyntaxTokenList) ||
                         (x.PropertyType.IsGenericType && (x.PropertyType.GetGenericTypeDefinition() == typeof(SyntaxList<>) ||
                                                           x.PropertyType.GetGenericTypeDefinition() == typeof(SeparatedSyntaxList<>)))))
            .OrderBy(x => x.MetadataToken).ToArray();
        props[t] = p;
        return p;
    }

    static void Node(SyntaxNode n)
    {
        w.WriteStartObject();
        w.WriteString("k", n.Kind().ToString());
        w.WriteNumber("l", n.GetLocation().GetLineSpan().StartLinePosition.Line + 1);
        Semantics(n);
        foreach (var p in Props(n.GetType()))
        {
            object v;
            try { v = p.GetValue(n); } catch { continue; }
            if (v == null) continue;
            if (v is SyntaxNode c) { w.WritePropertyName(p.Name); Node(c); }
            else if (v is SyntaxToken tok)
            {
                if (tok.IsKind(SyntaxKind.None) || tok.IsMissing) continue;
                w.WriteString(p.Name, tok.ValueText);
            }
            else if (v is SyntaxTokenList tl)
            {
                w.WritePropertyName(p.Name); w.WriteStartArray();
                foreach (var t in tl) w.WriteStringValue(t.ValueText);
                w.WriteEndArray();
            }
            else if (v is System.Collections.IEnumerable list)
            {
                w.WritePropertyName(p.Name); w.WriteStartArray();
                foreach (var item in list) if (item is SyntaxNode sn) Node(sn);
                w.WriteEndArray();
            }
        }
        w.WriteEndObject();
    }

    static void Semantics(SyntaxNode n)
    {
        ISymbol decl = null;
        try { decl = model.GetDeclaredSymbol(n); } catch { }
        if (decl != null) w.WriteNumber("ds", S(decl));
        if (n is ExpressionSyntax e)
        {
            var ti = model.GetTypeInfo(e);
            if (ti.Type != null) w.WriteString("t", T(ti.Type));
            if (ti.ConvertedType != null && !SymbolEqualityComparer.Default.Equals(ti.Type, ti.ConvertedType))
            {
                w.WriteString("ct", T(ti.ConvertedType));
                var c = model.GetConversion(e);
                w.WriteString("conv", c.IsBoxing ? "boxing" : c.IsUserDefined ? "user" : c.IsNumeric ? "numeric" :
                    c.IsMethodGroup ? "methodgroup" : c.IsAnonymousFunction ? "lambda" : c.IsNullLiteral ? "null" :
                    c.IsEnumeration ? "enum" : c.IsReference ? "reference" : c.IsConstantExpression ? "constant" :
                    c.IsIdentity ? "identity" : c.IsNullable ? "nullable" : c.IsInterpolatedString ? "interpolated" : c.ToString());
            }
            var cv = model.GetConstantValue(e);
            if (cv.HasValue) { w.WritePropertyName("cv"); Const(cv.Value); }
        }
        if (n is ExpressionSyntax || n is ConstructorInitializerSyntax || n is AttributeSyntax)
        {
            var si = model.GetSymbolInfo(n);
            if (si.Symbol != null) w.WriteNumber("s", S(si.Symbol));
            else if (si.CandidateSymbols.Length > 0) w.WriteString("cand", si.CandidateReason.ToString());
        }
        if (n is ForEachStatementSyntax fe)
        {
            var fi = model.GetForEachStatementInfo(fe);
            if (fi.ElementType != null) w.WriteString("elem", T(fi.ElementType));
        }
    }

    static void Const(object v)
    {
        switch (v)
        {
            case null: w.WriteNullValue(); break;
            case bool b: w.WriteBooleanValue(b); break;
            case string s: w.WriteStringValue(s); break;
            case char ch: w.WriteNumberValue((int)ch); break;
            case double d: w.WriteStringValue("d:" + d.ToString("R", CultureInfo.InvariantCulture)); break;
            case float f: w.WriteStringValue("d:" + ((double)f).ToString("R", CultureInfo.InvariantCulture)); break;
            case decimal m: w.WriteStringValue("m:" + m.ToString(CultureInfo.InvariantCulture)); break;
            default: w.WriteStringValue("i:" + Convert.ToString(v, CultureInfo.InvariantCulture)); break;
        }
    }

    static string LuaName(IMethodSymbol m)
    {
        var root = m.OriginalDefinition;
        while (root.OverriddenMethod != null) root = root.OverriddenMethod.OriginalDefinition;
        if (root.MethodKind == MethodKind.PropertyGet || root.MethodKind == MethodKind.PropertySet) return root.Name;
        if (root.MethodKind == MethodKind.Constructor)
            return root.ContainingType.InstanceConstructors.Count(c => !c.IsImplicitlyDeclared) <= 1 ? root.Name
                : root.Name + "_" + (root.Parameters.Length == 0 ? "0" : string.Join("_", root.Parameters.Select(p => TypeTag(p.Type))));
        var scope = new List<INamedTypeSymbol>();
        for (var t = root.ContainingType; t != null; t = t.BaseType) scope.Add(t);
        if (root.ContainingType != null) scope.AddRange(root.ContainingType.AllInterfaces);
        int count = scope.SelectMany(t => t.GetMembers(root.Name)).OfType<IMethodSymbol>()
            .Count(x => x.OverriddenMethod == null);
        if (count <= 1) return root.Name;
        return root.Name + "_" + (root.Parameters.Length == 0 ? "0" : string.Join("_", root.Parameters.Select(p => TypeTag(p.Type))));
    }

    static string TypeTag(ITypeSymbol t) =>
        t is IArrayTypeSymbol a ? TypeTag(a.ElementType) + "Arr" :
        t is INamedTypeSymbol n && n.IsGenericType ? n.Name + string.Concat(n.TypeArguments.Select(TypeTag)) : t.Name;

    static bool FieldLike(IPropertySymbol p)
    {
        if (p.IsVirtual || p.IsOverride || p.IsAbstract || p.IsIndexer || p.ContainingType.TypeKind == TypeKind.Interface) return false;
        if (p.ContainingType.AllInterfaces.Any(i => i.GetMembers().Any(m => SymbolEqualityComparer.Default.Equals(p.ContainingType.FindImplementationForInterfaceMember(m), p))))
            return false;
        var syn = p.DeclaringSyntaxReferences.Select(r => r.GetSyntax()).OfType<PropertyDeclarationSyntax>().FirstOrDefault();
        if (syn == null || syn.ExpressionBody != null || syn.AccessorList == null) return false;
        return syn.AccessorList.Accessors.All(a => a.Body == null && a.ExpressionBody == null);
    }

    static void Sym(ISymbol s)
    {
        w.WriteStartObject();
        w.WriteString("kind", s.Kind.ToString());
        w.WriteString("name", s.Name);
        if (s.ContainingType != null) w.WriteString("ct", T(s.ContainingType));
        if (s.ContainingNamespace != null) w.WriteString("ns", s.ContainingNamespace.ToDisplayString());
        w.WriteBoolean("static", s.IsStatic);
        if (s.IsVirtual) w.WriteBoolean("virtual", true);
        if (s.IsOverride) w.WriteBoolean("override", true);
        if (s.IsAbstract) w.WriteBoolean("abstract", true);
        w.WriteBoolean("src", s.Locations.Any(l => l.IsInSource));
        w.WriteString("display", s.ToDisplayString());
        w.WriteString("access", s.DeclaredAccessibility.ToString());
        switch (s)
        {
            case IMethodSymbol m:
                w.WriteString("mk", m.MethodKind.ToString());
                w.WriteString("lua", LuaName(m));
                w.WriteString("ret", T(m.ReturnType));
                if (m.ReducedFrom != null) w.WriteBoolean("ext", true);
                if (m.IsExtensionMethod) w.WriteBoolean("extdecl", true);
                if (m.IsGenericMethod) w.WriteBoolean("generic", true);
                if (m.IsImplicitlyDeclared) w.WriteBoolean("implicit", true);
                if (m.IsAsync) w.WriteBoolean("async", true);
                if (m.AssociatedSymbol != null) w.WriteNumber("assoc", S(m.AssociatedSymbol));
                w.WritePropertyName("ps"); w.WriteStartArray();
                foreach (var p in m.Parameters)
                {
                    w.WriteStartObject(); w.WriteString("name", p.Name); w.WriteString("ty", T(p.Type));
                    w.WriteString("ref", p.RefKind.ToString()); if (p.IsParams) w.WriteBoolean("params", true);
                    if (p.HasExplicitDefaultValue) { w.WritePropertyName("default"); Const(p.ExplicitDefaultValue); }
                    w.WriteEndObject();
                }
                w.WriteEndArray();
                break;
            case IPropertySymbol p:
                w.WriteString("ty", T(p.Type));
                w.WriteBoolean("fieldlike", FieldLike(p));
                if (p.IsIndexer) w.WriteBoolean("indexer", true);
                w.WriteBoolean("has_get", p.GetMethod != null); w.WriteBoolean("has_set", p.SetMethod != null);
                break;
            case IFieldSymbol f:
                w.WriteString("ty", T(f.Type));
                if (f.IsConst) w.WriteBoolean("const", true);
                if (f.IsReadOnly) w.WriteBoolean("readonly", true);
                if (f.HasConstantValue) { w.WritePropertyName("cv"); Const(f.ConstantValue); }
                if (f.AssociatedSymbol != null) w.WriteBoolean("backing", true);
                break;
            case IEventSymbol ev:
                w.WriteString("ty", T(ev.Type));
                break;
            case ILocalSymbol l:
                w.WriteString("ty", T(l.Type));
                if (l.IsRef) w.WriteBoolean("isref", true);
                break;
            case IParameterSymbol p:
                w.WriteString("ty", T(p.Type)); w.WriteString("ref", p.RefKind.ToString());
                break;
            case ITypeSymbol t:
                w.WriteString("ty", T(t));
                break;
        }
        w.WriteEndObject();
    }

    static void TypeInfoJson(ITypeSymbol t)
    {
        w.WriteStartObject();
        w.WriteString("tk", t.TypeKind.ToString());
        w.WriteString("sp", t.SpecialType.ToString());
        w.WriteString("name", t.Name);
        w.WriteString("meta", t.MetadataName);
        if (t.ContainingNamespace != null) w.WriteString("ns", t.ContainingNamespace.ToDisplayString());
        if (t.ContainingType != null) w.WriteString("outer", T(t.ContainingType));
        w.WriteBoolean("src", t.Locations.Any(l => l.IsInSource));
        w.WriteBoolean("static", t.IsStatic);
        w.WriteBoolean("abstract", t.IsAbstract);
        w.WriteBoolean("valuetype", t.IsValueType);
        if (t.IsRecord) w.WriteBoolean("record", true);
        if (t.BaseType != null) w.WriteString("base", T(t.BaseType));
        if (t is IArrayTypeSymbol a) { w.WriteString("elem", T(a.ElementType)); w.WriteNumber("rank", a.Rank); }
        if (t is INamedTypeSymbol n)
        {
            w.WriteString("orig", T(n.OriginalDefinition));
            if (n.IsGenericType)
            {
                w.WritePropertyName("args"); w.WriteStartArray();
                foreach (var x in n.TypeArguments) w.WriteStringValue(T(x));
                w.WriteEndArray();
            }
            if (n.EnumUnderlyingType != null) w.WriteString("under", T(n.EnumUnderlyingType));
            if (n.DelegateInvokeMethod != null) w.WriteNumber("invoke", S(n.DelegateInvokeMethod));
            w.WritePropertyName("ifaces"); w.WriteStartArray();
            foreach (var i in n.AllInterfaces) w.WriteStringValue(T(i));
            w.WriteEndArray();
            if (n.Locations.Any(l => l.IsInSource) && n.TypeKind != TypeKind.Interface)
            {
                // interface members whose implementation has another Luau name: the emitter adds an alias
                w.WritePropertyName("aliases"); w.WriteStartArray();
                foreach (var i in n.AllInterfaces)
                    foreach (var m in i.GetMembers().OfType<IMethodSymbol>())
                    {
                        if (m.MethodKind != MethodKind.Ordinary) continue;
                        if (!(n.FindImplementationForInterfaceMember(m) is IMethodSymbol impl)) continue;
                        if (LuaName(impl) != LuaName(m)) { w.WriteStartArray(); w.WriteStringValue(LuaName(m)); w.WriteStringValue(LuaName(impl)); w.WriteEndArray(); }
                    }
                w.WriteEndArray();
            }
        }
        if (t is ITypeParameterSymbol tp)
        {
            w.WriteBoolean("ref_constraint", tp.HasReferenceTypeConstraint);
            w.WriteBoolean("val_constraint", tp.HasValueTypeConstraint);
        }
        w.WriteEndObject();
    }

    // ---- statement coverage: every statement directly inside a block or switch section gets `__ReportCov.Hit(line);`
    // in front of it (expression-bodied members and unbraced embedded statements count with their parent line) ----
    static string Cover(SyntaxTree tree)
    {
        var root = (CompilationUnitSyntax)new Coverer().Visit(tree.GetRoot());
        return root.ToFullString() + "\nstatic class __ReportCov { public static System.Collections.Generic.HashSet<int> Lines = new System.Collections.Generic.HashSet<int>(); public static void Hit(int l) { Lines.Add(l); } }\n";
    }

    class Coverer : CSharpSyntaxRewriter
    {
        static StatementSyntax Hit(SyntaxNode s) =>
            SyntaxFactory.ParseStatement($"__ReportCov.Hit({s.GetLocation().GetLineSpan().StartLinePosition.Line + 1});");

        public override SyntaxNode VisitBlock(BlockSyntax node)
        {
            var b = (BlockSyntax)base.VisitBlock(node);
            var stmts = new List<StatementSyntax>();
            for (int i = 0; i < b.Statements.Count; i++)
            {
                var orig = node.Statements[i];
                if (!(orig is LocalFunctionStatementSyntax)) stmts.Add(Hit(orig));
                stmts.Add(b.Statements[i]);
            }
            return b.WithStatements(SyntaxFactory.List(stmts));
        }

        public override SyntaxNode VisitSwitchSection(SwitchSectionSyntax node)
        {
            var s = (SwitchSectionSyntax)base.VisitSwitchSection(node);
            var stmts = new List<StatementSyntax>();
            for (int i = 0; i < s.Statements.Count; i++) { stmts.Add(Hit(node.Statements[i])); stmts.Add(s.Statements[i]); }
            return s.WithStatements(SyntaxFactory.List(stmts));
        }

    }
}
