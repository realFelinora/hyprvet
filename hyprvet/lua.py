"""A tiny Lua tokenizer.

We don't need to run Lua, only to find things like `hl.dsp.foo(` and the
keys inside `hl.config({ ... })`. So this just splits a file into tokens and
throws away comments. Strings are kept (we need them for event names).
"""

import re
from dataclasses import dataclass


@dataclass
class Token:
    kind: str   # "name", "string", "number", "op"
    value: str
    line: int
    col: int


_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER = re.compile(r"0[xX][0-9a-fA-F.]+(?:[pP][+-]?\d+)?|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?")
_LONG_OPEN = re.compile(r"\[(=*)\[")
# Longest operators first.
_OPS = ["...", "..", "==", "~=", "<=", ">=", "<<", ">>", "//", "::",
        "+", "-", "*", "/", "%", "^", "#", "&", "~", "|", "<", ">", "=",
        "(", ")", "{", "}", "[", "]", ";", ":", ",", "."]


def tokenize(src):
    tokens = []
    i, line, line_start = 0, 1, 0
    n = len(src)

    def skip_long(start, eq):
        """Return the index right after the matching ]==], plus newline count."""
        close = "]" + eq + "]"
        end = src.find(close, start)
        end = n if end == -1 else end + len(close)
        return end, src.count("\n", start, end)

    while i < n:
        c = src[i]

        if c == "\n":
            line += 1
            line_start = i + 1
            i += 1
            continue
        if c in " \t\r":
            i += 1
            continue

        col = i - line_start + 1

        # Comments: --[[ ... ]] or -- to end of line
        if src.startswith("--", i):
            m = _LONG_OPEN.match(src, i + 2)
            if m:
                i, nl = skip_long(m.end(), m.group(1))
                line += nl
                if nl:
                    line_start = src.rfind("\n", 0, i) + 1
            else:
                nxt = src.find("\n", i)
                i = n if nxt == -1 else nxt
            continue

        # Long strings: [[ ... ]] / [==[ ... ]==]
        m = _LONG_OPEN.match(src, i)
        if m:
            end, nl = skip_long(m.end(), m.group(1))
            body = src[m.end():end - len(m.group(1)) - 2]
            tokens.append(Token("string", body, line, col))
            line += nl
            if nl:
                line_start = src.rfind("\n", 0, end) + 1
            i = end
            continue

        # Quoted strings
        if c in "\"'":
            j = i + 1
            out = []
            while j < n and src[j] != c:
                if src[j] == "\\" and j + 1 < n:
                    out.append(src[j + 1])
                    j += 2
                    continue
                if src[j] == "\n":   # unfinished string, stop here
                    break
                out.append(src[j])
                j += 1
            tokens.append(Token("string", "".join(out), line, col))
            i = j + 1
            continue

        m = _NAME.match(src, i)
        if m:
            tokens.append(Token("name", m.group(), line, col))
            i = m.end()
            continue

        m = _NUMBER.match(src, i)
        if m and (c.isdigit() or (c == "." and i + 1 < n and src[i + 1].isdigit())):
            tokens.append(Token("number", m.group(), line, col))
            i = m.end()
            continue

        for op in _OPS:
            if src.startswith(op, i):
                tokens.append(Token("op", op, line, col))
                i += len(op)
                break
        else:
            i += 1  # unknown character, just skip it

    return tokens


def matching(tokens, i):
    """Given tokens[i] is an opening ( { or [, return the index of its closer."""
    pairs = {"(": ")", "{": "}", "[": "]"}
    depth = 0
    for j in range(i, len(tokens)):
        t = tokens[j]
        if t.kind != "op":
            continue
        if t.value in pairs:
            depth += 1
        elif t.value in pairs.values():
            depth -= 1
            if depth == 0:
                return j
    return len(tokens) - 1


def split_args(tokens, open_i):
    """Split the arguments of a call `(` at open_i into token ranges [(a, b), ...]."""
    close = matching(tokens, open_i)
    args, start, j = [], open_i + 1, open_i + 1
    while j < close:
        t = tokens[j]
        if t.kind == "op" and t.value in "({[":
            j = matching(tokens, j) + 1
            continue
        if t.kind == "op" and t.value == ",":
            args.append((start, j))
            start = j + 1
        j += 1
    if start < close:
        args.append((start, close))
    return args


def table_fields(tokens, open_i):
    """Walk the table literal whose `{` is at open_i.

    Yields (key, key_token, value_start, value_end) for every `key = value`
    entry. Positional entries are skipped.
    """
    close = matching(tokens, open_i)
    j = open_i + 1
    while j < close:
        start = j
        # find the end of this entry
        while j < close:
            t = tokens[j]
            if t.kind == "op" and t.value in "({[":
                j = matching(tokens, j) + 1
                continue
            if t.kind == "op" and t.value in ",;":
                break
            j += 1
        end = j
        j += 1

        if end - start >= 3 and tokens[start].kind == "name" \
                and tokens[start + 1].value == "=" and tokens[start + 1].kind == "op":
            yield tokens[start].value, tokens[start], start + 2, end
        elif end - start >= 5 and tokens[start].value == "[" and tokens[start + 1].kind == "string" \
                and tokens[start + 2].value == "]" and tokens[start + 3].value == "=":
            # ["some.key"] = value
            yield tokens[start + 1].value, tokens[start + 1], start + 4, end
