#!/usr/bin/env bash
set -euo pipefail

dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
bin="$HOME/.local/bin"
menu="${XDG_DATA_HOME:-$HOME/.local/share}/kio/servicemenus"

preset=""
trash=0

while (( $# )); do
    case "$1" in
        --trash-original)
            trash=1
            shift
            ;;
        --preset)
            preset="$(realpath -- "$2")"
            shift 2
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

for dep in python3 kdialog gio notify-send; do
    command -v "$dep" >/dev/null || {
        echo "Missing dependency: $dep"
        exit 1
    }
done

if ! command -v qdbus6 >/dev/null &&
   ! command -v qdbus-qt6 >/dev/null &&
   ! command -v qdbus >/dev/null &&
   ! command -v qdbus-qt5 >/dev/null &&
   [[ ! -x /usr/lib/qt6/bin/qdbus ]]; then
    echo "Missing qdbus: install Qt D-Bus utilities."
    exit 1
fi

if [[ -n "$preset" && ! -f "$preset" ]]; then
    echo "Preset not found: $preset"
    exit 1
fi

mkdir -p "$bin" "$menu"

launcher="$bin/3mf-to-ad5x-dolphin"

{
    echo '#!/usr/bin/env bash'
    printf 'export AD5X_PROCESS_PRESET=%q\n' "$preset"
    printf 'export AD5X_TRASH_ORIGINAL=%q\n' "$trash"
    printf 'exec bash %q "$@"\n' "$dir/convert-3mf-and-trash"
} > "$launcher"

chmod +x "$launcher"

python3 - "$dir/convert-3mf-ad5x.desktop" \
    "$menu/3mf-to-ad5x.desktop" "$launcher" <<'PY'
from pathlib import Path
import sys
import re

source, destination, launcher = sys.argv[1:]
text = Path(source).read_text()
# Escape reserved characters for the Desktop Entry Exec field.
quoted = launcher.replace("\\", "\\\\\\\\")
for char in ('"', '$', '`'):
    quoted = quoted.replace(char, "\\\\" + char)
quoted = quoted.replace("%", "%%")
text = re.sub(r'^Exec=.*$', lambda _: f'Exec="{quoted}" %F',
              text, flags=re.M)
Path(destination).write_text(text)
PY

chmod +x "$menu/3mf-to-ad5x.desktop"

echo "Dolphin integration installed."
echo "Trash original: $trash"
echo "Process preset: ${preset:-disabled}"
echo "Keep the cloned repository in its current location."
