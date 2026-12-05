import argparse
import os
import sys

from . import __version__, report, scan, snapshots, stubs


def cmd_check(args):
    api = stubs.load(args.against)
    paths = args.paths or [scan.config_dir()]
    problems, n_files = scan.run(paths, api)
    if args.json:
        print(report.json_report(problems, n_files, api.label))
    else:
        print(report.full_report(problems, n_files, api.label))
    return 1 if any(p.level == "error" for p in problems) else 0


def cmd_compare(args):
    """What changed between two versions of the stubs."""
    old, new = stubs.load(args.old), stubs.load(args.new)
    sections = [
        ("options", old.config_keys, new.config_keys),
        ("events", old.events, new.events),
        ("functions", _api_names(old), _api_names(new)),
    ]
    print("%s -> %s\n" % (old.label, new.label))
    for title, a, b in sections:
        gone, added = sorted(a - b), sorted(b - a)
        if not gone and not added:
            continue
        print("%s:" % title)
        for x in gone:
            print("  - %s" % x)
        for x in added:
            print("  + %s" % x)
        print()
    return 0


def _api_names(api, cls_name="HL.API", prefix="hl."):
    out = set()
    cls = api.cls(cls_name)
    if cls is None:
        return out
    for name, type_str in cls.fields.items():
        if api.is_namespace(type_str):
            out |= _api_names(api, type_str, prefix + name + ".")
        else:
            out.add(prefix + name)
    return out


def cmd_snapshot(args):
    path = snapshots.create(scan.config_dir(), reason=args.note or "manual",
                            version=stubs.installed_version())
    print("saved %s" % os.path.basename(path))
    return 0


def cmd_list(args):
    items = snapshots.list_all()
    if not items:
        print("no snapshots yet")
        return 0
    for snap_id, info in items:
        print("%-22s %-14s %s" % (snap_id, info.get("hyprland", ""), info.get("reason", "")))
    return 0


def cmd_restore(args):
    try:
        before, extra = snapshots.restore(args.id, scan.config_dir(), stubs.installed_version())
    except LookupError as e:
        print("hyprvet: %s" % e, file=sys.stderr)
        return 2
    print("restored. your config from just before this is saved as %s" % before)
    if extra:
        print("these files weren't in the snapshot and were left as they are:")
        for f in extra:
            print("  " + f)
    print("run `hyprctl reload` to apply it")
    return 0


def cmd_diff(args):
    try:
        out = snapshots.diff(args.id, scan.config_dir())
    except LookupError as e:
        print("hyprvet: %s" % e, file=sys.stderr)
        return 2
    print(out or "no changes since that snapshot")
    return 0


def cmd_pacman_hook(args):
    from . import pacman_hook
    return pacman_hook.run()


def main(argv=None):
    p = argparse.ArgumentParser(prog="hyprvet",
                                description="Check your Hyprland Lua config and keep it safe across updates.")
    p.add_argument("--version", action="version", version="hyprvet " + __version__)
    sub = p.add_subparsers(dest="cmd", metavar="command")

    c = sub.add_parser("check", help="check your config (default)")
    c.add_argument("paths", nargs="*", help="files or folders (default: ~/.config/hypr)")
    c.add_argument("--against", metavar="FILE",
                   help="hl.meta.lua or a hyprland .pkg.tar.zst to check against (default: installed)")
    c.add_argument("--json", action="store_true", help="print JSON instead")
    c.set_defaults(fn=cmd_check)

    c = sub.add_parser("compare", help="show what changed between two Hyprland versions")
    c.add_argument("old", help="hl.meta.lua or package file")
    c.add_argument("new", help="hl.meta.lua or package file")
    c.set_defaults(fn=cmd_compare)

    c = sub.add_parser("snapshot", help="save a copy of your config now")
    c.add_argument("note", nargs="?", help="a note to remember why")
    c.set_defaults(fn=cmd_snapshot)

    c = sub.add_parser("list", help="list saved snapshots")
    c.set_defaults(fn=cmd_list)

    c = sub.add_parser("restore", help="put a snapshot back")
    c.add_argument("id", help="snapshot id, the start of one, or 'last'")
    c.set_defaults(fn=cmd_restore)

    c = sub.add_parser("diff", help="what changed since a snapshot")
    c.add_argument("id", help="snapshot id, the start of one, or 'last'")
    c.set_defaults(fn=cmd_diff)

    c = sub.add_parser("pacman-hook", help=argparse.SUPPRESS)
    c.set_defaults(fn=cmd_pacman_hook)

    args = p.parse_args(argv)
    if not args.cmd:
        args = p.parse_args(["check"] + (argv if argv is not None else sys.argv[1:]))
    try:
        return args.fn(args)
    except FileNotFoundError as e:
        print("hyprvet: %s: %s" % (e.strerror, e.filename), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
