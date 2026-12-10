# Version
3

# Coding Rules (Pointer)

This project's rules live in two files in the project root:

- `CODING_RULES.md` — code quality and conventions. BINDING for all code work in
  this repository, always.
- `IMPLEMENTATION_FLOW.md` — the end-to-end flow to follow when planning and
  implementing a change (checks, gates, Definition of Done).

MANDATORY: Before writing or editing ANY code, you MUST Read BOTH files in full
**in the current session**. Do not rely on memory of a previous session, a
summary, or partial reads.

If you are about to make a code change and have not read both files in this
session: STOP, read them, then continue.

An external tool may orchestrate the implementation itself. When a skill or run
states that the implementation is orchestrated, ignore `IMPLEMENTATION_FLOW.md`
entirely — the orchestrator runs those steps as its own phases. `CODING_RULES.md`
stays binding either way.

Next to `CODING_RULES.md`, apply also writes `CODING_RULES_PLAN.md`,
`CODING_RULES_REVIEW.md` and `CODING_RULES_CODE.md`. When an orchestrator's run
instructions name one of these step files, that file replaces `CODING_RULES.md`
for that run; without such an instruction, `CODING_RULES.md` stays binding in full.

Do not inline rules back into this file and do not use `@import` for either file —
they are intentionally referenced, not imported.

# graphify

This project's code directory is `power_renamer/`.

## Code Analysis

Two analysis modes of the cli-code-analyzer (machine-local path in
`tools/analyze_code_config.bat`, copied from `tools/analyze_code_config.example.bat`):

**Changed-files run (default after implementing a feature or fixing a bug):**

```bash
powershell -Command "cmd /c '.\tools\analyze_changed_and_new_files.bat'"
```

Uses `--only-changed --fail-on-warnings`: only files new/modified vs git `HEAD` (untracked
included) are reported, and any warning or error exits non-zero. The Tickets Watcher runs it as
a `code_quality` analysis command.

**Full run (whole-project audits):**

```bash
powershell -Command "cmd /c '.\tools\analyze_code.bat'"
```

Results land in `code_analysis_results/` as per-rule CSV files; a missing CSV means that rule
found nothing. `code_analysis_rules.json` ignores Ruff `W191` (the code is indented with tabs)
and `E501` (no line-length limit is used in this project).
