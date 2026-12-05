# hyprvet

Checks your Hyprland Lua config for things that don't exist anymore, and saves a copy of it every time pacman updates Hyprland.

Since the move to Lua in 0.55, almost every release has renamed or removed something. Usually you only find out after logging back in, when a bind does nothing or the config throws errors. hyprvet tells you **before** the update, and if something still breaks you can go back with one command.

```
$ hyprvet
~/.config/hypr/hyprland.lua
     11:18  warning unknown option decoration.blur.sise  did you mean decoration.blur.size?
     14:14  warning unknown option misc.vfr  moved to debug.vfr in 0.55
     19:88  warning hl.bind() doesn't take 'lockd'  did you mean 'locked'?
     20:28  error   hl.dsp.window.toggle_float doesn't exist  use hl.dsp.window.float({ action = "toggle" })
     21:28  error   hl.dsp.window.fullscren doesn't exist  did you mean hl.dsp.window.fullscreen?
     25:7   warning unknown event 'window.opened'  did you mean 'window.open'?

~/.config/hypr/scripts/volume.sh
      2:1   warning old hyprctl dispatch syntax (dispatch workspace ...)  write: hyprctl dispatch "hl.dsp.focus({ workspace = 3 })"
      3:1   warning hyprctl keyword doesn't work with a Lua config  use hyprctl eval 'hl.config({ ... })' instead

2 errors, 6 warnings in 9 files (checked against Hyprland 0.57.2-2)
```

## How it knows

Hyprland ships a file called `hl.meta.lua` (in `/usr/share/hypr/stubs/`). It's generated from Hyprland's source and lists every `hl.*` function, dispatcher, config option and event that version has. hyprvet reads that file, so it's never out of date and there's no list to maintain by hand.

When pacman is about to update Hyprland, the new package is already downloaded. hyprvet pulls `hl.meta.lua` out of it and checks your config against the version you're **about** to install.

## What it checks

- `hl.something()` calls that don't exist (typos, removed or renamed dispatchers). Simple aliases like `local dsp = hl.dsp` are followed too.
- Option names inside `hl.config({ ... })` and `hl.get_config("...")`
- Fields passed to `hl.bind()`, `hl.monitor()`, `hl.device()` etc.
- Event names in `hl.on("...")`
- Shell scripts (and `exec_cmd` strings) still using the old `hyprctl dispatch workspace 3` form or `hyprctl keyword`, which don't work with a Lua config. For the common old dispatchers it tells you what to write instead.

It reads every `.lua` file and script under `~/.config/hypr`, skipping folders like `backups/`.

## Install

```sh
git clone https://github.com/realFelinora/hyprvet
cd hyprvet
sudo make install
```

That installs the `hyprvet` command and the pacman hook. Only needs Python 3 and `bsdtar` (both already on any Arch install). To remove it: `sudo make uninstall`.

## Usage

```sh
hyprvet                     # check ~/.config/hypr
hyprvet check some/file.lua other/folder
hyprvet check --against hyprland-0.58.0-1-x86_64.pkg.tar.zst   # check against a version you don't have yet
hyprvet check --json        # for scripts and bars

hyprvet snapshot "before trying a new blur"
hyprvet list
hyprvet diff last           # what changed since the last snapshot
hyprvet restore last        # put it back, then: hyprctl reload

hyprvet compare old.pkg.tar.zst new.pkg.tar.zst   # every option/function added or removed between two versions
```

`check` exits with 1 if it found errors, so it can go in a pre-commit hook for your dotfiles.

## The pacman hook

On every Hyprland upgrade you'll see something like:

```
:: Running pre-transaction hooks...
(1/1) Saving your Hyprland config and checking it against the new version...
hyprvet: saved config for you (undo with: hyprvet restore 2026-12-05_15-27-11)
hyprvet: your config looks fine for Hyprland 0.57.2-2
```

It never stops the update, it only tells you. Snapshots go to `~/.local/state/hyprvet/snapshots/` and are plain folders, so you can also just open them. The hook keeps the last 10 automatic ones; the ones you make yourself are never deleted. Files over 20 MB (wallpapers) aren't copied.

The hook runs as root but drops to your user before touching anything in your home.

## When it's wrong

The stubs are very good but not perfect. For example `hl.bind(..., { mouse = true })` works but isn't listed, and window rules take any effect without listing them. Those are handled in [`hyprvet/extras.py`](hyprvet/extras.py), which is a short file with plain lists. If hyprvet complains about something that works for you, add it there and open a PR.

The same file has the hints for renamed things ("moved to debug.vfr in 0.55") and the table of old dispatcher names.

## Limits

It reads your config, it doesn't run it. So it can't follow names built at runtime (`hl[name]()`), and it can't tell you whether a *value* is right, only whether the name exists. Values that are wrong are still Hyprland's job: `hyprctl configerrors`.

## Changing the code

It's plain Python with no dependencies, about 1200 lines.

| file | what it does |
| --- | --- |
| `extras.py` | hand-made fixes and hints, start here |
| `checks.py` | every check is one function, listed at the bottom |
| `stubs.py` | reads `hl.meta.lua` |
| `lua.py` | small Lua tokenizer |
| `snapshots.py` | snapshot / restore / diff |
| `pacman_hook.py` | what pacman runs |
| `cli.py`, `report.py` | commands and output |

Run it from the repo without installing: `python -m hyprvet`. Tests: `make test`.

## License

MIT
