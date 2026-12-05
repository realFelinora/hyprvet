"""Find the files to check and run the checks on them."""

import os

from . import checks, extras, lua


def config_dir(home=None):
    if home:
        return os.path.join(home, ".config", "hypr")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "hypr")


def find_files(paths):
    """Expand folders into the Lua files and scripts inside them."""
    out = []
    for p in paths:
        if os.path.isfile(p):
            out.append(p)
            continue
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in extras.SKIP_DIRS)
            for name in sorted(files):
                if name.endswith(extras.SKIP_SUFFIXES):
                    continue
                if name.endswith(".lua") or name.endswith(extras.SCRIPT_SUFFIXES):
                    out.append(os.path.join(root, name))
    return out


def check_file(path, api):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError as e:
        return [checks.Problem(path, 0, 0, checks.ERROR, "can't read file: %s" % e.strerror)]

    problems = []
    if path.endswith(".lua"):
        tokens = lua.tokenize(text)
        for check in checks.LUA_CHECKS:
            problems.extend(check(path, tokens, api))
    else:
        for check in checks.SCRIPT_CHECKS:
            problems.extend(check(path, text, api))
    return problems


def run(paths, api):
    """Returns (problems, number_of_files_checked)."""
    files = find_files(paths)
    problems = []
    for f in files:
        problems.extend(check_file(f, api))
    return problems, len(files)
