---
name: github-tech-writing
description: >-
  Write and verify technical Markdown documentation (READMEs, architecture
  reports, design docs, math-heavy guides) so equations, Mermaid diagrams,
  tables, and links render cleanly on GitHub Flavored Markdown (GFM) without
  MathJax/KaTeX errors. Use whenever creating or editing technical `.md` files
  containing math, diagrams, or code references.
---

# GitHub-Safe Technical Markdown Writing

Follow these rules whenever creating or editing technical `.md` documents that
will be rendered on GitHub (and in standard Markdown previews).

## 1. Display Math (`$$`) Rules

GitHub Flavored Markdown does **not** reliably parse `$$` display-math blocks
when they are indented inside bullet (`*` / `-`) or numbered (`1.`) lists, or
when `$$` appears on the same line as the equation.

1. **Always place `$$` at column 0**—never indented inside a list item.
   - When equations belong to numbered or bulleted steps, use bold paragraph
     headings (`**1. Normalize:**`, `**2. Evaluate:**`) instead of indented
     `$$` under list items.
2. **Always put opening and closing `$$` on their own lines**, with a blank
   line before the opening `$$` and a blank line after the closing `$$`.
3. **Never write single-line `$$...$$`** blocks.
4. **Use `\lt` and `\gt`** instead of raw `<` and `>` inside math blocks so
   HTML sanitizers never misparse `<x` as a tag.
5. **Avoid underscores inside `\text{...}`** (e.g., write `\text{bank}` or
   move code identifiers like `` `bank_count()` `` outside math into inline
   code spans).

## 2. Inline Math (`` $`...`$ ``) Rules

In GFM, Markdown processes emphasis (`_..._`, `*...*`) and backslash escapes
(`\_`, `\&`, `\{`, `\}`, `\\`) inside plain `$...$` **before** MathJax runs.
For example, `$(a_{i-1}, a_i)$` is mangled into `<em>` italics by Markdown,
and `$\text{bank\_count}$` triggers `'_' allowed only in math mode`.

1. **Always use GitHub's backtick-protected inline math syntax `` $`...`$ ``**
   for inline equations (especially any expression containing `_`, `*`, `\`,
   `{`, `}`, `<`, or `>`).
2. **Even inside `` $`...`$ ``:**
   - Never put an unescaped `_` inside `\text{...}`. Prefer putting code
     identifiers with underscores (e.g., `` `bank_id` ``, `` `bank_count()` ``)
     in backtick code spans outside math.
   - Use `\lbrace` / `\rbrace` for set braces for maximum portability.
3. **No inner spaces around `$`:** if plain `$...$` is ever used for trivial
   expressions without `_`/`*`/`\`, write `$2^k$`, never `$ 2^k $`.

## 3. Mermaid Diagram Rules

1. Use only GitHub-supported diagram types (`flowchart TD/LR`, `graph TD/LR`,
   `sequenceDiagram`, `stateDiagram-v2`, `classDiagram`, `erDiagram`,
   `xychart-beta`).
2. **Always double-quote node labels** that contain punctuation such as
   parentheses, brackets, colons, slashes, or operators:
   `A["Normalize PA -> DA (subtract hole)"]`.
3. Keep labels concise and avoid raw HTML tags inside labels when plain text
   suffices.

## 4. Technical Accuracy & Hygiene

1. Verify every file link, line number, CLI flag, and worked numerical example
   directly against the codebase before finalizing.
2. Use consistent hex digit widths in memory-map ASCII diagrams and tables.

## 5. Mandatory Verification Step

After creating or editing **any** technical `.md` file, run the bundled
validator [check_gfm_markdown.py](./scripts/check_gfm_markdown.py) (resolved
relative to this `SKILL.md` directory) and fix all reported issues until it
exits with status `0`:

```bash
python3 <skill_dir>/scripts/check_gfm_markdown.py path/to/doc.md
```
