# 0008. History stores the whole analysis, and the clip

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Decision.** Each record keeps the full analysis payload plus the
recording (`data/clips/`, most recent 50, pruned on save, deleted with the
record). "Open analysis" rehydrates the result view.

**Why.** Text-only rows could not restore the waveform or the error
markers, which are the parts a learner replays.

**Consequence.** Rows saved before this change reopen as disabled. Disk
use is bounded by the prune limit (`KEEP_CLIPS`).
