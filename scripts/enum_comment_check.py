"""Locate named ST ENUM members lacking their own Chinese line comment.

This lexical check does not compile ST or assess engineering semantic quality.
"""
from __future__ import annotations
import re


def _tokens(content: str) -> list[tuple[str, str, int, int]]:
    tokens = []
    index = 0
    while index < len(content):
        char = content[index]
        if char.isspace():
            index += 1
            continue
        if content.startswith("//", index):
            end = content.find("\n", index)
            index = len(content) if end < 0 else end
            continue
        if content.startswith("(*", index):
            depth = 1
            index += 2
            while index < len(content) and depth:
                if content.startswith("(*", index): depth += 1; index += 2
                elif content.startswith("*)", index): depth -= 1; index += 2
                else: index += 1
            continue
        start = index
        if char in ("'", '"'):
            quote = char
            index += 1
            while index < len(content):
                if content[index] == "$": index += 2
                elif content[index] == quote:
                    if index + 1 < len(content) and content[index + 1] == quote: index += 2
                    else: index += 1; break
                else: index += 1
            tokens.append(("string", content[start:index], start, index))
            continue
        match = re.compile(r"[A-Za-z_][A-Za-z0-9_]*").match(content, index)
        if match:
            index += len(match.group())
            tokens.append(("identifier", match.group(), start, index))
        else:
            index += 1
            tokens.append(("symbol", char, start, index))
    return tokens


def _has_chinese_line_comment(content: str, anchors: list[int]) -> bool:
    for anchor in anchors:
        end = content.find("\n", anchor)
        tail = content[anchor:len(content) if end < 0 else end]
        comment = re.match(r"^[ \t\r]*(?:,[ \t\r]*)?//(?P<text>.*)$", tail)
        if comment and re.search(r"[\u3400-\u9fff]", comment.group("text")):
            return True
    return False


def lint_enum_element_comments(path: str, content: str) -> list[str]:
    """Check every named TYPE enum, including implicit and inline-list members."""
    tokens = _tokens(content)
    issues = []
    index = 0
    while index + 3 < len(tokens):
        if not (tokens[index][0] == "identifier" and tokens[index][1].upper() == "TYPE"
                and tokens[index + 1][0] == "identifier" and tokens[index + 2][1] == ":"
                and tokens[index + 3][1] == "("):
            index += 1
            continue
        cursor = index + 4
        depth = 1
        segment = []

        def finish(separator=None):
            if not segment or segment[0][0] != "identifier": return
            member = segment[0]
            anchors = [segment[-1][3]]
            if separator is not None: anchors.append(separator[3])
            if not _has_chinese_line_comment(content, anchors):
                line = content.count("\n", 0, member[2]) + 1
                issues.append(f"{path}:{line}: ENUM_ELEMENT_CHINESE_COMMENT: enum element '{member[1]}' requires its own Chinese // meaning comment; semantic accuracy requires human review.")

        while cursor < len(tokens):
            token = tokens[cursor]
            value = token[1] if token[0] == "symbol" else ""
            if value == "(": depth += 1
            elif value == ")":
                depth -= 1
                if depth == 0:
                    finish()
                    break
            if value == "," and depth == 1:
                finish(token)
                segment = []
            else: segment.append(token)
            cursor += 1
        index = cursor + 1
    return issues
