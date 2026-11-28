# 0010. ASCII-only launcher

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Decision.** `run_app.bat` prints English, ASCII-only messages; Korean
guidance lives in the READMEs.

**Why.** cmd.exe reads batch files by byte offset. Non-ASCII text
desynchronises the parser, and later lines execute truncated — observed
directly (`REM --- create the virtual…` ran as `reate the virtual…`).

**Consequence.** The launcher is less friendly to read, and correct
everywhere.
