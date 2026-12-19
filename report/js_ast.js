// RePort Engine JS/TS frontend helper: parses ONE source file with the official TypeScript compiler API and prints a
// JSON syntax tree annotated with checker types. It never executes the source.
//   node js_ast.js <typescript-module-dir> <js|ts>   (source on stdin)
// Output: {"ast": node, "diagnostics": [{line, msg, code, phase}], "types_trusted": bool}
// Every node: {kind, line, ...children}; expressions also carry `ty` (num|str|bool|nullish|arr|map|set|obj|fn|any,
// with "?" when the type also includes null/undefined) and, for enum member accesses, `const`.
"use strict";
const ts = require(process.argv[2]);
const mode = process.argv[3];
const src = require("fs").readFileSync(0, "utf8");
const FILE = mode === "ts" ? "/report/input.ts" : "/report/input.js";
// the only ambient declaration besides the ES2022 library: DOM and Node globals stay undeclared on purpose
const GLOBALS = "/report/globals.d.ts";
const GLOBALS_SRC = "declare var console: { log(...data: any[]): void };\n";

const options = {
  target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext, lib: ["lib.es2022.d.ts"], types: [], noEmit: true,
  allowJs: true, checkJs: mode === "js", strict: mode === "ts", noImplicitAny: false, skipLibCheck: true,
};
const host = ts.createCompilerHost(options, true);
const baseGet = host.getSourceFile.bind(host);
host.getSourceFile = (name, lang, onErr) => {
  if (name === FILE) return ts.createSourceFile(name, src, lang, true, mode === "ts" ? ts.ScriptKind.TS : ts.ScriptKind.JS);
  if (name === GLOBALS) return ts.createSourceFile(name, GLOBALS_SRC, lang, true, ts.ScriptKind.TS);
  return baseGet(name, lang, onErr);
};
const baseExists = host.fileExists.bind(host);
host.fileExists = (n) => n === FILE || n === GLOBALS || baseExists(n);
const program = ts.createProgram([FILE, GLOBALS], options, host);
const sf = program.getSourceFile(FILE);
const checker = program.getTypeChecker();

const line = (n) => sf.getLineAndCharacterOfPosition(n.getStart ? n.getStart(sf) : n.pos).line + 1;
const diags = [];
const syn = program.getSyntacticDiagnostics(sf);
const sem = syn.length ? [] : program.getSemanticDiagnostics(sf);
for (const [phase, list] of [["syntax", syn], ["types", sem]])
  for (const d of list)
    diags.push({ phase, code: d.code, line: d.start === undefined ? 0 : sf.getLineAndCharacterOfPosition(d.start).line + 1,
                 msg: ts.flattenDiagnosticMessageText(d.messageText, "\n") });

const F = ts.TypeFlags;
// SyntaxKind has aliases (FirstStatement = VariableStatement ...): keep the canonical name
const KN = {};
for (const [k, v] of Object.entries(ts.SyntaxKind))
  if (typeof v === "number" && (KN[v] === undefined || /^(First|Last)/.test(KN[v]))) KN[v] = k;
function cat(t, depth = 0) {
  if (!t || depth > 4) return "any";
  if (t.flags & (F.Any | F.Unknown | F.Never)) return "any";
  if (t.flags & F.BooleanLike) return "bool";
  if (t.isUnion && t.isUnion()) {
    let nullable = false; const cs = new Set();
    for (const m of t.types) { const c = cat(m, depth + 1); if (c === "nullish") nullable = true; else cs.add(c.replace("?", "")); }
    if (cs.size === 0) return "nullish";
    if (cs.size !== 1) return "any";
    return [...cs][0] + (nullable ? "?" : "");
  }
  if (t.flags & F.NumberLike) return "num";
  if (t.flags & F.StringLike) return "str";
  if (t.flags & (F.Undefined | F.Null | F.Void)) return "nullish";
  if (t.flags & F.TypeParameter) { const c = checker.getBaseConstraintOfType(t); return c && c !== t ? cat(c, depth + 1) : "any"; }
  if (t.flags & F.Object) {
    if (checker.isArrayType(t) || checker.isTupleType(t)) return "arr";
    const s = t.getSymbol && t.getSymbol();
    const n = s && s.getName();
    if (n === "Map" || n === "ReadonlyMap") return "map";
    if (n === "Set" || n === "ReadonlySet") return "set";
    if (n === "String" || n === "Number" || n === "Boolean") return "any";  // boxed primitives
    if (t.getCallSignatures().length) return "fn";
    return "obj";
  }
  if (t.flags & F.Intersection) return "obj";
  return "any";
}

// keys never serialized: bookkeeping, and type-level syntax (types are erased; the checker answers type questions)
const SKIP = new Set(["parent", "pos", "end", "flags", "modifierFlagsCache", "transformFlags", "id", "symbol", "localSymbol",
  "locals", "nextContainer", "flowNode", "emitNode", "original", "jsDoc", "jsDocCache", "endFlowNode", "returnFlowNode",
  "type", "typeParameters", "typeArguments", "kind", "contextualType", "inferenceContext", "fallbackFlowNode",
  "decorators", "illegalDecorators", "numericLiteralFlags", "hasExtendedUnicodeEscape", "isUnterminated",
  "templateFlags", "rawText", "escapedText", "autoGenerate", "emitFlags", "singleQuote", "hasTrailingComma",
  "resolvedSymbol", "resolvedType", "imports", "moduleAugmentations", "ambientModuleNames", "identifiers",
  "text", "languageVersion", "fileName", "path", "resolvedPath", "originalFileName", "scriptKind", "statements_",
  "lineMap", "bindDiagnostics", "parseDiagnostics", "nodeCount", "identifierCount", "symbolCount", "pragmas",
  "referencedFiles", "typeReferenceDirectives", "libReferenceDirectives", "amdDependencies", "commentDirectives",
  "externalModuleIndicator", "setExternalModuleIndicator", "jsDocParsingMode", "impliedNodeFormat",
  "packageJsonLocations", "packageJsonScope", "endOfFileToken", "classifiableNames", "version", "isDeclarationFile",
  "hasNoDefaultLib", "languageVariant", "redirectInfo", "checkJsDirective", "commonJsModuleIndicator"]);

function ser(n) {
  const o = { kind: KN[n.kind], line: line(n) };
  if (ts.isIdentifier(n) || ts.isPrivateIdentifier(n)) o.text = n.text;
  else if (ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n) || n.kind === ts.SyntaxKind.TemplateHead ||
           n.kind === ts.SyntaxKind.TemplateMiddle || n.kind === ts.SyntaxKind.TemplateTail) o.text = n.text;
  else if (ts.isNumericLiteral(n)) o.value = Number(n.text);
  else if (n.kind === ts.SyntaxKind.BigIntLiteral || n.kind === ts.SyntaxKind.RegularExpressionLiteral) o.text = n.text;
  if (ts.isVariableDeclarationList(n))
    o.decl = n.flags & ts.NodeFlags.Const ? "const" : n.flags & ts.NodeFlags.Let ? "let" : (n.flags & ts.NodeFlags.Using ? "using" : "var");
  if (ts.isPrefixUnaryExpression(n) || ts.isPostfixUnaryExpression(n)) o.op = KN[n.operator];
  if (ts.isBinaryExpression(n)) o.op = KN[n.operatorToken.kind];
  if (n.modifiers) o.mods = n.modifiers.map((m) => KN[m.kind]);
  if (ts.isEnumDeclaration(n)) o.members_const = n.members.map((m) => checker.getConstantValue(m) ?? null);
  if (ts.isHeritageClause(n)) o.token = KN[n.token];
  if (n.asteriskToken) o.generator = true;
  if (n.dotDotDotToken) o.rest = true;
  if (n.questionDotToken) o.optional = true;
  if (ts.isExpression(n) || ts.isIdentifier(n)) {
    try { o.ty = cat(checker.getTypeAtLocation(n)); } catch (e) { o.ty = "any"; }
  }
  if (ts.isPropertyAccessExpression(n) || ts.isElementAccessExpression(n)) {
    // enum member access (the checker folds only const enums itself): use the member's constant value
    const key = ts.isPropertyAccessExpression(n) ? n.name : (ts.isStringLiteral(n.argumentExpression) ? n.argumentExpression : undefined);
    const sym = key && checker.getSymbolAtLocation(key);
    const c = sym && (sym.flags & ts.SymbolFlags.EnumMember) && sym.valueDeclaration ? checker.getConstantValue(sym.valueDeclaration) : undefined;
    if (c !== undefined) o.const = c;
  }
  for (const key of Object.keys(n)) {
    if (SKIP.has(key) || key === "modifiers" || key === "operatorToken" || key === "asteriskToken" || key === "questionDotToken" ||
        key === "dotDotDotToken" || key === "token") continue;
    const v = n[key];
    if (v && typeof v === "object" && typeof v.kind === "number") o[key] = ser(v);
    else if (Array.isArray(v) && (v.length === 0 || (v[0] && typeof v[0].kind === "number"))) o[key] = v.map(ser);
  }
  return o;
}

// lint-style checker errors that say nothing about the soundness of the inferred types
const LINT = new Set([2869, 2871, 2872, 2873, 6133, 6196, 6198, 2367, 7027, 7028]);
process.stdout.write(JSON.stringify({ ast: ser(sf), diagnostics: diags,
  types_trusted: syn.length === 0 && sem.every((d) => LINT.has(d.code)) }));
