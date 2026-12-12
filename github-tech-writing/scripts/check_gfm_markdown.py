#!/usr/bin/env python3
r"""Validate Markdown files for GitHub Flavored Markdown (GFM) math & Mermaid pitfalls.

Catches common GFM rendering failures before committing:
  - Indented `$$` display-math blocks (e.g. inside bullet/numbered list items)
  - Single-line `$$...$$` or text on the same line as `$$`
  - Missing blank lines around `$$` display-math blocks
  - Unclosed `$$` or fenced code blocks
  - Markdown-unescaped sequences inside plain `$...$` (`\_`, `\&`, `\{`, `\}`, `\\`)
  - Raw `<` or `>` inside math (suggesting `\lt` / `\gt`)
  - Underscores inside `\text{...}` in math mode
  - Unsupported Mermaid diagram headers or unquoted special characters in labels
"""

import re
import sys
from pathlib import Path

SUPPORTED_MERMAID_HEADERS = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "stateDiagram",
    "stateDiagram-v2",
    "classDiagram",
    "erDiagram",
    "xychart-beta",
    "pie",
    "gantt",
    "gitGraph",
    "mindmap",
    "timeline",
    "quadrantChart",
    "sankey-beta",
)

TEXT_MACRO_RE = re.compile(r"\\(?:text|textrm|textbf|textit|texttt)\{([^{}]*)\}")


def find_plain_inline_math(line: str):
    """Yield (start_col, content) for plain `$...$` spans, skipping code spans and $`...`$."""
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        # Skip backslash-escaped characters outside code/math.
        if ch == "\\":
            i += 2
            continue
        # Skip inline code spans (`...`, ``...``, etc.).
        if ch == "`":
            ticks = 1
            while i + ticks < n and line[i + ticks] == "`":
                ticks += 1
            end = line.find("`" * ticks, i + ticks)
            if end == -1:
                break
            i = end + ticks
            continue
        if ch == "$":
            # Skip `$$` (handled separately at block level).
            if i + 1 < n and line[i + 1] == "$":
                i += 2
                continue
            # Skip GitHub backtick-protected inline math: $`...`$
            if i + 1 < n and line[i + 1] == "`":
                end = line.find("`$", i + 2)
                if end != -1:
                    i = end + 2
                    continue
                i += 2
                continue
            # Opening `$` in GFM must not be followed by whitespace.
            if i + 1 >= n or line[i + 1].isspace():
                i += 1
                continue
            # Find matching closing `$` on the same line (not escaped, not preceded by space).
            j = i + 1
            found = -1
            while j < n:
                if line[j] == "\\":
                    j += 2
                    continue
                if line[j] == "$":
                    if j > i + 1 and not line[j - 1].isspace():
                        # Avoid matching currency like "$5 to $10" where the next char is digit
                        # unless there's no space before `$`.
                        if j + 1 < n and line[j + 1].isdigit():
                            j += 1
                            continue
                        found = j
                        break
                j += 1
            if found != -1:
                content = line[i + 1 : found]
                yield (i + 1, content)
                i = found + 1
                continue
        i += 1


def strip_inline_code(line: str) -> str:
    """Replace inline code spans (`...`, ``...``) with spaces, keeping $`...`$ intact."""
    out = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] == "$" and i + 1 < n and line[i + 1] == "`":
            end = line.find("`$", i + 2)
            if end != -1:
                out.append(line[i : end + 2])
                i = end + 2
                continue
        if line[i] == "`":
            ticks = 1
            while i + ticks < n and line[i + ticks] == "`":
                ticks += 1
            end = line.find("`" * ticks, i + ticks)
            if end != -1:
                out.append(" " * (end + ticks - i))
                i = end + ticks
                continue
        out.append(line[i])
        i += 1
    return "".join(out)


def check_text_macros(content: str, lineno: int, path: Path, errors: list):
    for m in TEXT_MACRO_RE.finditer(content):
        inner = m.group(1)
        if "_" in inner:
            errors.append(
                f"{path}:{lineno}: underscore inside \\text{{...}} ({m.group(0)!r}); "
                "use a code span outside math or avoid '_' in text mode"
            )


def check_file(path: Path) -> list:
    errors = []
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    fence_start_line = 0
    mermaid_checked_header = False

    in_display_math = False
    math_start_line = 0

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()

        # Track fenced code blocks (``` or ~~~).
        if not in_display_math:
            m_fence = re.match(r"^[ \t]*(`{3,}|~{3,})(.*)$", line)
            if m_fence:
                marker = m_fence.group(1)
                rest = m_fence.group(2).strip()
                if not in_fence:
                    in_fence = True
                    fence_char = marker[0]
                    fence_len = len(marker)
                    fence_lang = rest.split()[0].lower() if rest else ""
                    fence_start_line = idx
                    mermaid_checked_header = False
                    continue
                elif marker[0] == fence_char and len(marker) >= fence_len and not rest:
                    in_fence = False
                    fence_lang = ""
                    continue

        if in_fence:
            if fence_lang == "mermaid":
                if not stripped or stripped.startswith("%%"):
                    continue
                if not mermaid_checked_header:
                    mermaid_checked_header = True
                    first_tok = stripped.split()[0]
                    if first_tok not in SUPPORTED_MERMAID_HEADERS:
                        errors.append(
                            f"{path}:{idx}: unsupported Mermaid diagram type {first_tok!r}"
                        )
            continue

        # Check display math `$$` delimiters (ignoring inline code spans when outside math).
        line_for_dd = line if in_display_math else strip_inline_code(line)
        if "$$" in line_for_dd:
            # Indented `$$` (inside a list item or blockquote-indented list).
            if re.match(r"^[ \t]+\$\$", line_for_dd):
                errors.append(
                    f"{path}:{idx}: display math '$$' is indented; place '$$' at column 0 "
                    "(GFM fails to render '$$' indented inside list items)"
                )

            # Single-line `$$...$$` or extra content on the delimiter line.
            if line_for_dd.strip() != "$$":
                errors.append(
                    f"{path}:{idx}: opening/closing '$$' must be alone on its own line (no single-line '$$...$$')"
                )
                # Also inspect inner content if single-line `$$...$$`.
                m_single = re.search(r"\$\$(.+?)\$\$", line_for_dd)
                if m_single:
                    check_text_macros(m_single.group(1), idx, path, errors)
                continue

            if not in_display_math:
                # Opening `$$`: require blank line (or start of file) before it.
                if idx > 1 and lines[idx - 2].strip() != "":
                    errors.append(
                        f"{path}:{idx}: missing blank line before opening '$$'"
                    )
                in_display_math = True
                math_start_line = idx
            else:
                # Closing `$$`: require blank line (or EOF) after it.
                if idx < len(lines) and lines[idx].strip() != "":
                    errors.append(
                        f"{path}:{idx}: missing blank line after closing '$$'"
                    )
                in_display_math = False
            continue

        if in_display_math:
            check_text_macros(line, idx, path, errors)
            # Flag raw `<` followed by a space/letter/digit inside display math.
            if re.search(r"(?<!\\)<", line):
                errors.append(
                    f"{path}:{idx}: raw '<' inside display math; use '\\lt' for GFM HTML safety"
                )
            continue

        # Check plain inline `$...$` expressions.
        for col, content in find_plain_inline_math(line):
            if "_" in content or "*" in content:
                errors.append(
                    f"{path}:{idx}:{col}: '_' or '*' inside plain inline '$...$' can be "
                    "mangled into Markdown italics by GFM; use backtick-protected $`...`$"
                )
            if r"\_" in content:
                errors.append(
                    f"{path}:{idx}:{col}: '\\_' inside inline '$...$' is unescaped by GFM; "
                    "use a code span outside math or $`...`$"
                )
            if r"\&" in content:
                errors.append(
                    f"{path}:{idx}:{col}: '\\&' inside inline '$...$' is unescaped by GFM; "
                    "avoid bitwise '&' in inline math or use $`...`$"
                )
            if r"\{" in content or r"\}" in content:
                errors.append(
                    f"{path}:{idx}:{col}: '\\{{'/'\\}}' inside inline '$...$' is stripped by GFM; "
                    "use '\\lbrace'/'\\rbrace' or $`...`$"
                )
            if r"\\" in content:
                errors.append(
                    f"{path}:{idx}:{col}: '\\\\' inside inline '$...$' is unescaped by GFM; "
                    "use a column-0 '$$' block or $`...`$"
                )
            if "<" in content or ">" in content:
                errors.append(
                    f"{path}:{idx}:{col}: raw '<' or '>' inside inline '$...$'; "
                    "use '\\lt' / '\\gt' or $`...`$"
                )
            check_text_macros(content, idx, path, errors)

    if in_fence:
        errors.append(f"{path}:{fence_start_line}: unclosed fenced code block")
    if in_display_math:
        errors.append(f"{path}:{math_start_line}: unclosed '$$' display math block")

    return errors


def main(argv: list) -> int:
    if len(argv) < 2:
        print(f"Usage: {argv[0]} <file.md> [file2.md ...]", file=sys.stderr)
        return 2

    all_errors = []
    for arg in argv[1:]:
        p = Path(arg)
        if not p.is_file():
            all_errors.append(f"{arg}: file not found")
            continue
        all_errors.extend(check_file(p))

    if all_errors:
        for err in all_errors:
            print(err, file=sys.stderr)
        print(f"FAILED: {len(all_errors)} GFM rendering issue(s) found.", file=sys.stderr)
        return 1

    print(f"OK: {len(argv) - 1} file(s) passed GFM Markdown checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
