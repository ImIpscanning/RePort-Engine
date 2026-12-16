# Pipeline contracts

Each phase reads the project and returns a JSON result that is checkpointed in `.report/state.json` (`completed[phase].result`). A phase that raises is recorded in `failed` and retried within the budget (`run_phases(max_retries=1)`).

| Phase | Reads | Writes | Result contract |
|---|---|---|---|
| validate | report.project.json manifest | — | `{"manifest": "ok"}` or error |
| inspect | source folder (read-only) | output/analysis/*.json, `<artifact>.provenance.json` | detect profile: engine, engine_support, dimensionality, languages, assets, roms[], binaries[] (format/arch/platform), adapters, support, runtime, limitations, evidence, confidence, analysis[] (REA index: artifact, sha256, rea_version, records[{evidence_id, operation, file, provider, limitations}], errors) |
| import | source | input/ | `{files, bytes}` (budget 512 MiB) |
| transform | input/*.c, *.lua | output/luau/*.luau, *.ir.json, transform_report.json | `{file: transformed|unsupported|passthrough|needs-manual-fixes}` |
| assets | input/ | output/asset_manifest.json, output/models/*.fbx, *.blend, *.report.json | `{unique, total, models_converted, models_failed}`; each model: conversion {fbx, blend, verified, incompatible} |
| build | output/luau, input/report.game.json, runtime/ | output/place/{src, default.project.json, Game.rbxlx, Game.rbxl, sourcemap.json} | `{rojo_project, rbxlx, rbxl, rojo_log, runtime, typecheck{checked, errors, diagnostics}}` |
| test | input entry + trace spec, output/luau | .report/ref/, output/equivalence_report.json | `{verdict, frames_compared, mismatches, first_mismatch, max_abs_error, tolerance, notes}` |
| export | output/, state | export/ | `{export}` |

## report.game.json
`name`, `kind` (2d | 2.5d | 3d), `entry` (C file exporting `step(a,b,c)`), `host` (client Luau), game-specific config copied to `GameConfig`, `trace` {`inputs`: [[a,b,c],…], `fields`: {name: getter}, `tolerance`: {field: abs}}.

## IR (report/compiler.py)
`{ir_version, source_lang, globals[stmt], functions[{name, params[{name,type}], ret, body[stmt], provenance{lang,line}}], diagnostics[{level,line,msg}]}`; stmt kinds: local, assign, expr, return, break, if, while, for, block; expr kinds: num, var, cast, call, un, bin. Major version change = incompatible (`validate_ir`).

## REA evidence (accepted input)
REA `evidence_format: 2` records; accepted only when `subject.identity.sha256` equals the sha256 of the analysed artifact.
