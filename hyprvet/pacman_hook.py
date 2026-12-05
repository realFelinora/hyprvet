"""What runs when pacman is about to update Hyprland.

pacman calls `hyprvet pacman-hook` as root right before the new package is
installed, with the package names on stdin. For every user that has a Lua
config this:

  1. saves a snapshot of ~/.config/hypr (owned by that user)
  2. pulls the stubs out of the NEW package in pacman's cache and checks
     the config against them, so you see problems before you log back in

It never stops the update. If anything goes wrong it prints a line and
moves on.
"""

import glob
import os
import pwd
import subprocess
import sys

from . import scan, snapshots, stubs
from .report import short_report


def _users_with_lua_config():
    for u in pwd.getpwall():
        if u.pw_uid < 1000 or u.pw_uid >= 60000:
            continue
        cfg = scan.config_dir(u.pw_dir)
        if os.path.isfile(os.path.join(cfg, "hyprland.lua")):
            yield u, cfg


def _sync_version(pkg):
    out = subprocess.run(["pacman", "-Si", pkg], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if line.startswith("Version"):
            return line.split(":", 1)[1].strip()
    return None


def _cache_dirs():
    out = subprocess.run(["pacman-conf", "CacheDir"], capture_output=True, text=True).stdout.split()
    return out or ["/var/cache/pacman/pkg/"]


def _new_package_file(pkg):
    """Path of the package pacman is about to install, or None."""
    version = _sync_version(pkg)
    if not version:
        return None, None           # AUR / local package, not in the sync db
    for d in _cache_dirs():
        for f in glob.glob(os.path.join(d, "%s-%s-*.pkg.tar.*" % (pkg, version))):
            if not f.endswith(".sig"):
                return f, version
    return None, version


def _as_user(user, fn):
    """Run fn() in a child process that has dropped root and become the user,
    so files in their home are created by them and owned by them."""
    pid = os.fork()
    if pid == 0:
        code = 0
        try:
            os.setgid(user.pw_gid)
            os.initgroups(user.pw_name, user.pw_gid)
            os.setuid(user.pw_uid)
            os.environ.update(HOME=user.pw_dir, USER=user.pw_name)
            os.environ.pop("XDG_STATE_HOME", None)
            os.environ.pop("XDG_CONFIG_HOME", None)
            fn()
        except Exception as e:
            print("hyprvet: %s: %s" % (user.pw_name, e))
            code = 1
        sys.stdout.flush()
        os._exit(code)
    os.waitpid(pid, 0)


def run():
    targets = [line.strip() for line in sys.stdin if line.strip()] or ["hyprland"]
    users = list(_users_with_lua_config())
    if not users:
        return 0

    new_api = None
    for pkg in targets:
        try:
            pkg_file, version = _new_package_file(pkg)
            if pkg_file:
                new_api = stubs.load(pkg_file)
                new_api.label = "Hyprland " + version
                break
        except Exception as e:      # never break the update
            print("hyprvet: couldn't read the new package: %s" % e)

    old_version = stubs.installed_version()
    for user, cfg in users:
        def work(user=user, cfg=cfg):
            snap = snapshots.create(cfg, reason="before update from %s" % old_version,
                                    version=old_version, automatic=True)
            print("hyprvet: saved config for %s (undo with: hyprvet restore %s)"
                  % (user.pw_name, os.path.basename(snap)))
            if new_api is not None:
                problems, _ = scan.run([cfg], new_api)
                print(short_report(problems, new_api.label, user.pw_dir))
        sys.stdout.flush()
        _as_user(user, work)

    if new_api is None:
        print("hyprvet: new package not found in the cache, skipped the check "
              "(run `hyprvet check` after the update)")
    return 0
