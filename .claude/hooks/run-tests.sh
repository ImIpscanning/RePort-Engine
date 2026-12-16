#!/usr/bin/env sh
# PostToolUse hook: run the suite after edits to Python code; failures are shown to Claude (exit 2).
cd "$CLAUDE_PROJECT_DIR" || exit 0
python -m unittest discover -s tests -p "test_report.py" -q >/tmp/report-tests.log 2>&1 || { tail -20 /tmp/report-tests.log >&2; exit 2; }
