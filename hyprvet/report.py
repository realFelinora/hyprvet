"""Printing results."""

import json
import os
import sys
from itertools import groupby


def _colors():
    on = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    def c(code):
        return (lambda s: "\033[%sm%s\033[0m" % (code, s)) if on else (lambda s: s)
    return {"error": c("31"), "warning": c("33"), "dim": c("2"), "bold": c("1"), "ok": c("32")}


def pretty_path(path, home=None):
    home = home or os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + "/") else path


def summary(problems, n_files, label):
    errors = sum(p.level == "error" for p in problems)
    warnings = len(problems) - errors
    files = "%d file%s" % (n_files, "" if n_files == 1 else "s")
    if not problems:
        return "no problems in %s (checked against %s)" % (files, label)
    parts = []
    if errors:
        parts.append("%d error%s" % (errors, "" if errors == 1 else "s"))
    if warnings:
        parts.append("%d warning%s" % (warnings, "" if warnings == 1 else "s"))
    return "%s in %s (checked against %s)" % (", ".join(parts), files, label)


def full_report(problems, n_files, label):
    c = _colors()
    lines = []
    problems = sorted(problems, key=lambda p: (p.path, p.line, p.col))
    for path, group in groupby(problems, key=lambda p: p.path):
        lines.append(c["bold"](pretty_path(path)))
        for p in group:
            where = c["dim"]("%5d:%-3d" % (p.line, p.col))
            level = c[p.level]("%-7s" % p.level)
            hint = "  " + c["dim"](p.hint) if p.hint else ""
            lines.append("  %s %s %s%s" % (where, level, p.message, hint))
        lines.append("")
    s = summary(problems, n_files, label)
    lines.append(c["ok"](s) if not problems else s)
    return "\n".join(lines)


def short_report(problems, label, home=None):
    """For the pacman hook: a few lines, no colors."""
    if not problems:
        return "hyprvet: your config looks fine for %s" % label
    lines = ["hyprvet: %d thing%s in your config may break with %s:"
             % (len(problems), "" if len(problems) == 1 else "s", label)]
    problems = sorted(problems, key=lambda p: p.level != "error")
    for p in problems[:8]:
        hint = " (%s)" % p.hint if p.hint else ""
        lines.append("  %s:%d  %s%s" % (pretty_path(p.path, home), p.line, p.message, hint))
    if len(problems) > 8:
        lines.append("  ... and %d more, run `hyprvet check` to see all" % (len(problems) - 8))
    return "\n".join(lines)


def json_report(problems, n_files, label):
    return json.dumps({
        "checked_against": label,
        "files": n_files,
        "problems": [p.__dict__ for p in problems],
    }, indent=2)
