# KDE Dolphin integration

Convert 3MF projects to FlashForge AD5X directly from Dolphin,
with a native KDE progress window.

## Features

- Live conversion percentages and status messages
- Optional local OrcaSlicer process preset integration
- HueForge settings and color-schedule validation
- Existing output protection
- Original files preserved by default
- Optional automatic trashing
- Individual conversion logs

## Dependencies

- Bash
- Python 3
- KDialog
- qdbus (Qt 5 or Qt 6)
- GIO
- notify-send

For Debian 12 / KDE Plasma 5:

    sudo apt install python3 kdialog qdbus-qt5 libglib2.0-bin libnotify-bin

## Installation

From this directory:

    ./install.sh

To automatically trash originals after successful conversion:

    ./install.sh --trash-original

To integrate your own OrcaSlicer process preset:

    ./install.sh --preset "/path/to/process-preset.json"

Both options can be combined.

The preset merger preserves existing author process settings
and applies local post-processing integration when configured.

## Usage

Right-click a 3MF project in Dolphin and select Convert to AD5X.

The converted project will be saved alongside the original
with the _AD5X.3mf suffix.

Keep the cloned repository in its current location.
Restart Dolphin if the action does not immediately appear.

## Logs

Conversion logs are stored in:

    ~/.cache/3MF-to-AD5X/

## Limitations

Percentages combine measured archive-processing progress
with estimated stage weights.

Closing the progress window does not cancel conversion.

The installer targets KDE Frameworks 5.85 and newer.
Progress dialog tested successfully on KDE Plasma 6.

## Uninstallation

    ./uninstall.sh

This removes the installed menu and launcher without
removing the converter repository or converted projects.
