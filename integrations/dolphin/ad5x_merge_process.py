#!/usr/bin/env python3
"""Conservatively preserve author process settings in an AD5X 3MF.

Dolphin runs this *after* bambu2ad5x.py. Do NOT reapply the entire local
OrcaSlicer process preset: the incoming project can carry a carefully tuned
HueForge process (e.g. 0.08-mm layers, 100% infill, disabled supports).

Default policy:
    * Keep all existing print parameters, even if not listed in
      different_settings_to_system (old converters often got that list wrong).
    * Use the locally configured post_process commands for ZMOD integration.
    * Add local gcode_label_objects / prime_tower_enable_framework only if the
      converted project is missing them; never replace an existing value.
    * Never inject support, infill or wall-generator defaults by default.

--fill-missing-defaults opts in to adding *absent* quality/support options from
local preset; even in that mode, existing project values are never overwritten.
Only Metadata/project_settings.config is modified; all other ZIP members are
copied unchanged. Uses Python's standard library only.
"""
import argparse
import json
import os
import sys
import tempfile
import zipfile
from copy import deepcopy
from pathlib import Path

PROJECT = 'Metadata/project_settings.config'
ZMOD_POST_PROCESS = 'post_process'
OPTIONAL_INTEGRATION_KEYS = ('gcode_label_objects', 'prime_tower_enable_framework')
PRINT_DEFAULT_KEYS = ('enable_support', 'sparse_infill_pattern',
                      'support_on_build_plate_only', 'support_threshold_angle',
                      'wall_generator')


def merge(raw, profile, *, fill_missing_defaults=False):
    """Return (UTF-8 settings bytes, changed, report) without touching the ZIP."""
    project = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(project, dict):
        raise ValueError('The 3MF settings file is not a JSON object')
    if 'AD5X' not in str(project.get('printer_model', '')):
        raise ValueError('Not an AD5X project. Run 3MF-to-AD5X first.')
    if not isinstance(profile, dict):
        raise ValueError('Process preset must be a JSON object.')
    commands = profile.get(ZMOD_POST_PROCESS)
    if not isinstance(commands, list) or any(not isinstance(x, str) for x in commands):
        raise ValueError('Process preset post_process must be a list of commands.')

    diff = project.get('different_settings_to_system')
    if not isinstance(diff, list) or not diff or not isinstance(diff[0], str):
        raise ValueError('Missing/invalid process override tracking; refusing unsafe merge.')
    overrides = [x for x in diff[0].split(';') if x]
    marked = set(overrides)
    report = []
    modified = False

    def mark(key):
        nonlocal modified
        if key not in marked:
            overrides.append(key)
            marked.add(key)
            modified = True

    # This is the one intentionally forced item. An empty preset list does not
    # erase commands already embedded in the project.
    if commands:
        if project.get('post_process') != commands:
            project['post_process'] = deepcopy(commands)
            modified = True
            report.append(('SET', 'post_process', 'local ZMOD post-processing commands'))
        else:
            report.append(('OK', 'post_process', 'already matches local preset'))
        mark('post_process')
    else:
        report.append(('KEEP', 'post_process', 'empty local preset; existing commands kept'))
        if 'post_process' in project:
            mark('post_process')

    # These two integration toggles can be useful for the local setup, but
    # users' explicit 3MF process settings take priority over the preset.
    for key in OPTIONAL_INTEGRATION_KEYS:
        if key in project:
            report.append(('KEEP', key, 'existing 3MF value has priority'))
            mark(key)  # protect existing value against Orca preset inheritance
        elif key in profile:
            project[key] = deepcopy(profile[key])
            modified = True
            mark(key)
            report.append(('SET', key, 'missing in 3MF; filled from local preset'))
        else:
            report.append(('SKIP', key, 'not specified in 3MF or local preset'))

    # Never turn supports on, change infill pattern, alter wall generation, etc.
    # just because a value wasn't tagged in different_settings_to_system.
    for key in PRINT_DEFAULT_KEYS:
        if key in project:
            report.append(('KEEP', key, 'original 3MF process value'))
            mark(key)
        elif fill_missing_defaults and key in profile:
            project[key] = deepcopy(profile[key])
            modified = True
            mark(key)
            report.append(('SET', key, 'missing in 3MF; opt-in local default'))
        else:
            report.append(('SKIP', key, 'not modified (preserve inherited process default)'))

    # Always disable arc fitting, regardless of the local Process preset.
    if project.get("enable_arc_fitting") != "0":
        project["enable_arc_fitting"] = "0"
        modified = True
        report.append(("SET", "enable_arc_fitting", "forced OFF for AD5X"))

    if "enable_arc_fitting" not in marked:
        overrides.append("enable_arc_fitting")
        marked.add("enable_arc_fitting")
        modified = True

    if modified:
        diff[0] = ';'.join(overrides)
    data = json.dumps(project, indent=4, ensure_ascii=False).encode('utf-8') if modified else raw
    return data, modified, report


def replace_config(path, updated):
    """Safely overwrite the generated project only after ZIP integrity checks."""
    fd, tmp = tempfile.mkstemp(prefix='.ad5x-process-', suffix='.3mf', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as output, \
             zipfile.ZipFile(path, 'r') as src, \
             zipfile.ZipFile(output, 'w') as dst:
            dst.comment = src.comment
            members = src.infolist()
            if sum(i.filename == PROJECT for i in members) != 1:
                raise ValueError('The project must have exactly one project_settings.config.')
            for info in members:
                payload = updated if info.filename == PROJECT else src.read(info)
                dst.writestr(info, payload)
        with zipfile.ZipFile(tmp) as check:
            bad = check.testzip()
            if bad:
                raise ValueError(f'3MF validation failed: {bad}')
            json.loads(check.read(PROJECT).decode('utf-8-sig'))
        os.chmod(tmp, path.stat().st_mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('project', type=Path, help='3MF converted by bambu2ad5x.py')
    parser.add_argument('--preset', type=Path, required=True, help='Your OrcaSlicer Process preset JSON')
    parser.add_argument('--dry-run', action='store_true', help='Report without modifying the 3MF')
    parser.add_argument('--fill-missing-defaults', action='store_true',
                        help='Opt in to local support/infill/wall defaults only when absent from 3MF')
    args = parser.parse_args()
    project_path = args.project.expanduser().resolve()
    with args.preset.expanduser().resolve().open(encoding='utf-8-sig') as f:
        preset = json.load(f)
    with zipfile.ZipFile(project_path) as z:
        if z.namelist().count(PROJECT) != 1:
            raise ValueError('This 3MF must have exactly one OrcaSlicer settings file.')
        raw = z.read(PROJECT)
    updated, changed, report = merge(raw, preset, fill_missing_defaults=args.fill_missing_defaults)
    for state, key, description in report:
        print(f'{state:4} {key:35} {description}')
    if args.dry_run:
        print('DRY RUN — archive unchanged')
    elif changed:
        replace_config(project_path, updated)
        print('Updated:', project_path)
    else:
        print('No changes necessary.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        sys.exit(1)
