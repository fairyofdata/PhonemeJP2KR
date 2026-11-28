# 0009. System fonts, no webfont

- Status: accepted · recorded 2026-09-21 (git, the decision date itself is not recorded)

**Context.** The header rendered as mangled glyphs in the user's browser
while body text was fine.

**Decision.** No `@import` from Google Fonts; a system CJK stack, named
explicitly on the elements that need it.

**Why.** Streamlit's stylesheet sets Source Sans (no CJK coverage)
directly on markdown content, which beats an inherited app-level font, so
every kanji fell back per glyph. Naming the font on the element fixes it;
dropping the webfont also removes an external fetch the page never needed.

**Consequence.** Typography depends on what the OS ships. Any new custom
element must name the font stack (`FONT` / `FONT_KR` in `src/ui.py`).
