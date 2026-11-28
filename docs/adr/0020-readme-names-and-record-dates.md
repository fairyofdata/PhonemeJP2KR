# 0020. README file names README_KR.md and README_JP.md; record dates for undated decisions

- Status: accepted (2026-11-28) · decided by the owner (standard harness format pass)

## Context
Other repositories use `README_KR.md` and `README_JP.md`; this one used `README_kr.md` and `README_jp.md`. Decisions 1-19 carried no date, so the index date column was empty.

## Decision
- Rename to `README_KR.md` (source) and `README_JP.md`, and fix the references in the repository.
- For decisions 1-19, the status line carries the git date on which the decision was first written down, marked `recorded YYYY-MM-DD`. It is not put in the decision-date slot, because the decision may have been made earlier.

## Consequences
- External links to the old README file names break.
