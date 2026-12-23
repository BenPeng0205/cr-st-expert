"""Deterministic ST paragraph boundaries; not responsibility or semantic analysis."""
from __future__ import annotations

import re


def _masked_lines(content: str) -> list[tuple[str, bool]]:
    """Mask strings/comments without moving newlines; retain true // starts."""
    chars = list(content)
    line_comment_starts: set[int] = set()
    i, block_depth = 0, 0
    while i < len(chars):
        if block_depth:
            if content.startswith("(*", i):
                block_depth += 1
                chars[i:i + 2] = "  "
                i += 2
            elif content.startswith("*)", i):
                block_depth -= 1
                chars[i:i + 2] = "  "
                i += 2
            else:
                if chars[i] != "\n":
                    chars[i] = " "
                i += 1
        elif content.startswith("(*", i):
            block_depth = 1
            chars[i:i + 2] = "  "
            i += 2
        elif content.startswith("//", i):
            line_comment_starts.add(i)
            while i < len(chars) and chars[i] != "\n":
                chars[i] = " "
                i += 1
        elif content[i] in ("'", '"'):
            quote = content[i]
            chars[i] = "X"
            i += 1
            while i < len(chars):
                if content[i] == "$" and i + 1 < len(chars):
                    chars[i:i + 2] = "XX"
                    i += 2
                elif content[i] == quote:
                    chars[i] = "X"
                    i += 1
                    if i < len(chars) and content[i] == quote:
                        chars[i] = "X"
                        i += 1
                    else:
                        break
                else:
                    if chars[i] != "\n":
                        chars[i] = "X"
                    i += 1
        else:
            i += 1
    result = []
    offset = 0
    for raw, masked in zip(content.splitlines(keepends=True), "".join(chars).splitlines(keepends=True)):
        first = offset + len(raw) - len(raw.lstrip(" \t"))
        result.append((masked.rstrip("\r\n"), first in line_comment_starts))
        offset += len(raw)
    return result


def lint_paragraph_layout(path: str, content: str) -> list[str]:
    """Check explicit small comments and certain sibling/control boundaries only."""
    lines = content.splitlines()
    lexical = _masked_lines(content)
    issues: list[str] = []
    active = False
    parens = 0
    previous = None  # (line index, indent, kind, completed)
    comment_group = []
    call_indent = None

    def issue(index: int, code: str, message: str) -> None:
        issues.append(f"{path}:{index + 1}: {code}: {message}")

    for index, ((masked, line_comment), raw) in enumerate(zip(lexical, lines)):
        stripped = raw.strip()
        code = masked.strip()
        if line_comment and re.fullmatch(r"//\s*===\s*IMPLEMENTATION\s*===", stripped):
            active, parens, previous, comment_group, call_indent = True, 0, None, [], None
            continue
        if line_comment and re.match(r"//\s*===\s*(METHOD|ACTION|PROPERTY|GET|SET)\b", stripped):
            active, previous, comment_group = False, None, []
            continue
        if not active:
            continue
        if not code:
            if line_comment and stripped.startswith("///"):
                previous, comment_group = None, []
            elif line_comment and not stripped.startswith("// ===") and parens == 0:
                # Incomplete expressions and call pins are not new paragraphs.
                if previous is None or previous[3] or previous[2] == "OPEN":
                    if not comment_group:
                        if previous and previous[3] and index == previous[0] + 1:
                            issue(index, "PARAGRAPH_SEPARATOR", "small-section comment needs one real blank line after preceding code.")
                    if comment_group and any(not lines[n].strip() for n in range(comment_group[-1] + 1, index)):
                        issue(comment_group[-1], "PARAGRAPH_COMMENT_ATTACH", "small-section comment group must be contiguous and touch its code.")
                    comment_group.append(index)
            continue

        # Closing a nested construct is not a new engineering section.
        if previous and previous[2] == "END" and re.match(r"END_(IF|CASE|FOR|WHILE|REPEAT)\b", code, re.I):
            if any(not lines[n].strip() for n in range(previous[0] + 1, index)) and all(not lines[n].strip() for n in range(previous[0] + 1, index)):
                issue(index, "PARAGRAPH_CLOSURE", "consecutive outward closures must stay together.")

        indent = len(masked) - len(masked.lstrip())
        if comment_group:
            last = comment_group[-1]
            if index > last + 1 and any(not lines[n].strip() for n in range(last + 1, index)):
                issue(last, "PARAGRAPH_COMMENT_ATTACH", "small-section comment must immediately precede its code.")
            comment_group = []

        starts_control = bool(re.match(r"(IF|CASE|FOR|WHILE|REPEAT)\b", code, re.I))
        if previous and starts_control and parens == 0 and indent == previous[1] and previous[2] in {"END", "CALL"}:
            blanks = sum(not lines[n].strip() for n in range(previous[0] + 1, index))
            if blanks != 1:
                issue(index, "PARAGRAPH_SEPARATOR", "sibling control sections or call-to-control boundary require exactly one blank line.")

        before = parens
        if before == 0 and re.match(r"[A-Za-z_]\w*(?:\.\w+)*\s*\(", code):
            call_indent = indent
        parens += masked.count("(") - masked.count(")")
        parens = max(0, parens)
        completed = code.endswith(";") and parens == 0
        kind = "CODE"
        effective_indent = indent
        if re.match(r"END_(IF|CASE|FOR|WHILE|REPEAT)\b", code, re.I):
            kind = "END"
        elif completed and call_indent is not None:
            kind, effective_indent, call_indent = "CALL", call_indent, None
        elif re.search(r"\b(THEN|ELSE|DO|OF)\s*$", code, re.I) or code.upper() == "REPEAT":
            kind = "OPEN"
        previous = (index, effective_indent, kind, completed)
    return issues
