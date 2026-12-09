#!/usr/bin/env bash
set -e

rm -f -- "$HOME/.local/bin/3mf-to-ad5x-dolphin"
rm -f -- "${XDG_DATA_HOME:-$HOME/.local/share}/kio/servicemenus/3mf-to-ad5x.desktop"

echo "Dolphin integration removed."
