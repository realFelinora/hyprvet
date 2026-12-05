"""Copies of ~/.config/hypr so an update can be undone.

A snapshot is just a folder:

    ~/.local/state/hyprvet/snapshots/2026-12-05_14-03-22/
        info.json      when, which Hyprland version, why
        files/         copy of ~/.config/hypr

Nothing clever, so you can also look at them or copy files back by hand.
"""

import difflib
import json
import os
import shutil
import time

# Files bigger than this (wallpapers etc.) are not copied.
MAX_FILE_SIZE = 20 * 1024 * 1024
# Only automatic snapshots (made by the pacman hook) are cleaned up.
KEEP_AUTOMATIC = 10


def snapshots_dir(home=None):
    if home:
        return os.path.join(home, ".local", "state", "hyprvet", "snapshots")
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "hyprvet", "snapshots")


def create(config_dir, reason="manual", version="", automatic=False, home=None):
    root = snapshots_dir(home)
    name = time.strftime("%Y-%m-%d_%H-%M-%S")
    dest = os.path.join(root, name)
    n = 1
    while os.path.exists(dest):          # two snapshots in the same second
        n += 1
        dest = os.path.join(root, "%s_%d" % (name, n))

    skipped = []

    def ignore(folder, names):
        out = []
        for nm in names:
            full = os.path.join(folder, nm)
            if os.path.isfile(full) and os.path.getsize(full) > MAX_FILE_SIZE:
                skipped.append(os.path.relpath(full, config_dir))
                out.append(nm)
        return out

    shutil.copytree(config_dir, os.path.join(dest, "files"), symlinks=True, ignore=ignore)
    info = {
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "reason": reason,
        "hyprland": version,
        "automatic": automatic,
        "skipped_big_files": skipped,
    }
    with open(os.path.join(dest, "info.json"), "w") as f:
        json.dump(info, f, indent=2)

    if automatic:
        _prune(root)
    return dest


def list_all(home=None):
    """Newest first. Each item: (id, info dict)."""
    return list_all_in(snapshots_dir(home))


def find(snap_id, home=None):
    """Accept a full id, a unique start of one, or 'last'."""
    items = list_all(home)
    if not items:
        raise LookupError("there are no snapshots yet")
    if snap_id in ("last", "latest"):
        return items[0][0]
    matches = [i for i, _ in items if i.startswith(snap_id)]
    if len(matches) != 1:
        raise LookupError("no snapshot matches '%s'" % snap_id if not matches
                          else "'%s' matches more than one snapshot" % snap_id)
    return matches[0]


def restore(snap_id, config_dir, version=""):
    """Copy a snapshot back. Makes a snapshot of the current state first,
    so a restore can itself be undone. Files that exist now but not in the
    snapshot are left alone; they are returned so the caller can list them."""
    snap_id = find(snap_id)
    src = os.path.join(snapshots_dir(), snap_id, "files")
    before = create(config_dir, reason="before restoring %s" % snap_id, version=version)

    extra = []
    for root, _, files in os.walk(config_dir):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), config_dir)
            if not os.path.lexists(os.path.join(src, rel)):
                extra.append(rel)

    shutil.copytree(src, config_dir, symlinks=True, dirs_exist_ok=True)
    return os.path.basename(before), sorted(extra)


def diff(snap_id, config_dir):
    """Unified diff from the snapshot to the current config, as text."""
    snap_id = find(snap_id)
    src = os.path.join(snapshots_dir(), snap_id, "files")
    rels = set()
    for base in (src, config_dir):
        for root, _, files in os.walk(base):
            for name in files:
                rels.add(os.path.relpath(os.path.join(root, name), base))

    out = []
    for rel in sorted(rels):
        old = _read_lines(os.path.join(src, rel))
        new = _read_lines(os.path.join(config_dir, rel))
        if old is None and new is None or old == new:
            continue
        out.extend(difflib.unified_diff(old or [], new or [],
                                        "snapshot/" + rel, "now/" + rel))
    return "".join(out)


def _read_lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.readlines()
    except (OSError, UnicodeDecodeError):
        return None


def _prune(root):
    autos = [i for i, info in list_all_in(root) if info.get("automatic")]
    for old in autos[KEEP_AUTOMATIC:]:
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)


def list_all_in(root):
    if not os.path.isdir(root):
        return []
    out = []
    for name in sorted(os.listdir(root), reverse=True):
        try:
            with open(os.path.join(root, name, "info.json")) as f:
                out.append((name, json.load(f)))
        except (OSError, ValueError):
            continue
    return out
