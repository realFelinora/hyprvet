#!/bin/sh
hyprctl dispatch workspace 3
hyprctl keyword general:gaps_in 10
hyprctl dispatch "hl.dsp.window.closee()"
hyprctl dispatch "$1"
