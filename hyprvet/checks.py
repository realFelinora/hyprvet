"""The actual checks.

Each check is a plain function that gets a file and yields Problems.
To add a new check, write a function and put it in LUA_CHECKS or
SCRIPT_CHECKS at the bottom.
"""

import difflib
import re
from dataclasses import dataclass

from . import extras, lua
from .stubs import fun_params

ERROR = "error"      # will break when Hyprland loads the config
WARNING = "warning"  # probably wrong, Hyprland may ignore it or complain


@dataclass
class Problem:
    path: str
    line: int
    col: int
    level: str
    message: str
    hint: str = ""


def suggest(word, options, n=1):
    found = difflib.get_close_matches(word, list(options), n=n, cutoff=0.6)
    return found[0] if found else ""


# ------------------------------------------------------------ hl.* calls

def _chains(tokens):
    """Find every `hl.a.b.c` in the file.

    Yields (start_index, [names after hl], index_after_chain).
    Also follows simple aliases like `local dsp = hl.dsp`.
    """
    aliases = {}
    i = 0
    while i < len(tokens):
        t = tokens[i]
        prev = tokens[i - 1] if i else None
        is_start = t.kind == "name" and not (prev and prev.kind == "op" and prev.value in (".", ":"))
        if is_start and (t.value == "hl" or t.value in aliases):
            names = list(aliases.get(t.value, []))
            j = i + 1
            while j + 1 < len(tokens) and tokens[j].value == "." and tokens[j].kind == "op" \
                    and tokens[j + 1].kind == "name":
                names.append(tokens[j + 1].value)
                j += 2
            # remember `local x = hl.something`
            if i >= 3 and tokens[i - 1].value == "=" and tokens[i - 3].value == "local" \
                    and tokens[i - 2].kind == "name" and (j >= len(tokens) or tokens[j].value not in "(.:{"):
                aliases[tokens[i - 2].value] = names
            if names or t.value != "hl":
                yield i, names, j
            i = j
            continue
        i += 1


def resolve(api, names, start_cls="HL.API"):
    """Walk names through the API classes.

    Returns (bad_index, cls_at_failure, final_type).
    bad_index is None when everything exists (or we can't tell).
    """
    cls = api.cls(start_cls)
    final_type = None
    for idx, name in enumerate(names):
        if cls is None or cls.open:
            return None, None, None
        if name not in cls.fields:
            return idx, cls, None
        final_type = cls.fields[name]
        if api.is_namespace(final_type):
            cls = api.cls(final_type)
            continue
        return None, None, final_type   # a function or value, stop here
    return None, None, final_type


def check_api_calls(path, tokens, api):
    for i, names, after in _chains(tokens):
        bad, cls, final_type = resolve(api, names)
        if bad is not None:
            shown = "hl." + ".".join(names[:bad + 1])
            tip = suggest(names[bad], cls.fields)
            hint = extras.HINTS.get(shown) or \
                ("did you mean hl.%s?" % ".".join(names[:bad] + [tip]) if tip else "")
            tok = tokens[i]
            yield Problem(path, tok.line, tok.col, ERROR, "%s doesn't exist" % shown, hint)
            continue

        if final_type and after < len(tokens) and tokens[after].value in ("(", "{"):
            yield from _check_call_args(path, tokens, after, names, final_type, api)


def _check_call_args(path, tokens, open_i, names, fun_type, api):
    if tokens[open_i].value == "{":            # hl.config{ ... } without parens
        args = [(open_i, lua.matching(tokens, open_i) + 1)]
    else:
        args = lua.split_args(tokens, open_i)
    params = fun_params(fun_type)

    for (a, b), (_, ptype) in zip(args, params):
        if tokens[a].value != "{" or lua.matching(tokens, a) != b - 1:
            continue                           # not a plain table literal
        if ptype == "HL.ConfigOpt":
            yield from _check_config_table(path, tokens, a, "", api)
            continue
        cls = api.cls(ptype)
        if cls is None or cls.open or not cls.fields:
            continue
        for key, tok, _, _ in lua.table_fields(tokens, a):
            if key not in cls.fields:
                tip = suggest(key, cls.fields)
                yield Problem(path, tok.line, tok.col, WARNING,
                              "hl.%s() doesn't take '%s'" % (".".join(names), key),
                              "did you mean '%s'?" % tip if tip else "")


# ------------------------------------------------------------ config options

def _config_hint(key, api):
    if key in extras.HINTS:
        return extras.HINTS[key]
    leaf = key.rsplit(".", 1)[-1]
    moved = sorted(k for k in api.config_keys if k.rsplit(".", 1)[-1] == leaf)
    if len(moved) == 1:
        return "maybe %s?" % moved[0]
    section = key.rsplit(".", 1)[0] if "." in key else ""
    siblings = [k for k in api.config_keys if k.startswith(section + ".")] if section else api.config_keys
    tip = suggest(key, siblings) or suggest(key, api.config_keys)
    return "did you mean %s?" % tip if tip else ""


def _check_config_table(path, tokens, open_i, prefix, api):
    sections = api.section_names()
    for key, tok, vs, ve in lua.table_fields(tokens, open_i):
        full = prefix + key
        if full in api.config_keys:
            continue
        is_table = tokens[vs].value == "{" and lua.matching(tokens, vs) == ve - 1
        if full in sections:
            if is_table:
                yield from _check_config_table(path, tokens, vs, full + ".", api)
            else:
                yield Problem(path, tok.line, tok.col, WARNING,
                              "'%s' is a section, it needs a table like %s = { ... }" % (full, key))
            continue
        if is_table:
            tip = suggest(full, sections)
            yield Problem(path, tok.line, tok.col, WARNING, "unknown section %s" % full,
                          "did you mean %s?" % tip if tip else "")
            continue
        yield Problem(path, tok.line, tok.col, WARNING,
                      "unknown option %s" % full, _config_hint(full, api))


def check_string_args(path, tokens, api):
    """hl.on("event") and hl.get_config("option")."""
    for i, names, after in _chains(tokens):
        if after + 1 >= len(tokens) or tokens[after].value != "(" or tokens[after + 1].kind != "string":
            continue
        tok = tokens[after + 1]
        if names == ["on"] and tok.value not in api.events:
            tip = suggest(tok.value, api.events)
            yield Problem(path, tok.line, tok.col, WARNING, "unknown event '%s'" % tok.value,
                          "did you mean '%s'?" % tip if tip else "")
        elif names == ["get_config"] and tok.value not in api.config_keys:
            yield Problem(path, tok.line, tok.col, WARNING, "unknown option %s" % tok.value,
                          _config_hint(tok.value, api))


# ------------------------------------------------------------ hyprctl in scripts

_HYPRCTL = re.compile(r"\bhyprctl\b[^\n|;&]*?\b(dispatch|keyword)\s+(['\"]?)([^\s'\"]+)([^\n|;&'\"]*)")


def hyprctl_problems(path, text, api, first_line=1, col_offset=0):
    for m in _HYPRCTL.finditer(text):
        verb, arg = m.group(1), m.group(3)
        line = first_line + text.count("\n", 0, m.start())
        col = m.start() - (text.rfind("\n", 0, m.start()) + 1) + 1 + col_offset
        if arg.startswith("$") or arg.startswith("-"):
            continue   # a variable or a flag, can't know

        if verb == "keyword":
            yield Problem(path, line, col, WARNING,
                          "hyprctl keyword doesn't work with a Lua config",
                          "use hyprctl eval 'hl.config({ ... })' instead")
            continue

        if arg.startswith("hl."):
            # Check the Lua expression itself. Take the rest of the quoted part.
            expr = text[m.start(3):text.find(m.group(2), m.start(3)) if m.group(2) else m.end(3)]
            for p in check_api_calls(path, lua.tokenize(expr), api):
                yield Problem(path, line, col, p.level, p.message, p.hint)
            continue

        template = extras.OLD_DISPATCHERS.get(arg)
        if template:
            hint = "write: hyprctl dispatch \"%s\"" % template.format(args=m.group(4).strip())
        else:
            hint = "Lua configs want a Lua call, e.g. hyprctl dispatch 'hl.dsp.focus({ workspace = 3 })'"
        yield Problem(path, line, col, WARNING,
                      "old hyprctl dispatch syntax (dispatch %s ...)" % arg, hint)


def check_hyprctl_in_lua(path, tokens, api):
    """exec_cmd("hyprctl dispatch workspace 3") inside the Lua config."""
    for t in tokens:
        if t.kind == "string" and "hyprctl" in t.value:
            yield from hyprctl_problems(path, t.value, api, t.line, t.col)


def check_hyprctl_in_script(path, text, api):
    yield from hyprctl_problems(path, text, api)


# Add new checks here.
LUA_CHECKS = [check_api_calls, check_string_args, check_hyprctl_in_lua]
SCRIPT_CHECKS = [check_hyprctl_in_script]
