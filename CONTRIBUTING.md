# Contributing

Thanks for helping! Ground rules:

1. **Authorized content only.** Never add commercial games, ROMs, extracted assets or reconstructed code you cannot
   redistribute. Examples must be original and CC0/MIT.
2. **No result without evidence.** A feature is "verified" only with an automated test or a recorded command that ran.
   Do not mark Studio behaviour as tested unless it ran in Studio. Never weaken a test to make it pass.
3. **Pinned tools.** New external tools go in `tools.lock.json` with official URL, version, licence and sha256.

## Dev setup
```
scripts/setup.ps1        # Windows   (or: sh scripts/setup.sh)
python scripts/doctor.py
python -m report verify  # all Python + Luau suites
python -m report audit   # docs/registry consistency
```

## Pull requests
- One topic per PR; update `CHANGELOG.md` (Unreleased) and `docs/REQUIREMENTS.md` statuses when behaviour changes.
- Add/adjust tests next to the change (`tests/`, `tests/luau/`).
- Agents/skills are generated: edit `scripts/gen_claude_config.py`, then run it.
- Commit messages: imperative mood, short subject.
