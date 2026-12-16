---
name: Bug report
about: Report a layout defect, linter false positive, or build failure
title: "[bug]: "
labels: bug
---

## Summary

Describe the bug clearly and concisely.

## Minimal Reproduction

Attach or paste a minimal Markdown document that reproduces the issue:

```markdown
---
title: "Minimal Repro"
palette: riso
---

## Section {#sec desc="Description."}
```

## Command & Output

```bash
uv run next-chapter build ...
```

## Environment

- Next Chapter version (`next-chapter --version`):
- OS:
- Pandoc version (`pandoc --version`):
- TeX engine (`xelatex` / `lualatex` / `tectonic`):
