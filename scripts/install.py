#!/usr/bin/env python3
"""Plan or install the explicitly listed suite payload; never copy Codex state."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex-root', type=Path, default=Path.home() / '.codex')
    parser.add_argument('--workspace-root', type=Path, default=Path.home() / 'civ5')
    parser.add_argument('--apply', action='store_true', help='copy the planned files')
    parser.add_argument('--overwrite', action='store_true', help='allow replacing different existing files')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'EXPORT_MANIFEST.json').read_text())
    plan = []
    conflicts = []
    for record in manifest['files']:
        relative = PurePosixPath(record['path'])
        if relative.is_absolute() or '..' in relative.parts or relative.parts[0] not in {'.codex', 'civ5'}:
            raise SystemExit('Unsafe or unknown manifest path')
        source = ROOT / relative
        data = source.read_bytes()
        if source.is_symlink() or hashlib.sha256(data).hexdigest() != record['export_sha256']:
            raise SystemExit('Export integrity check failed: ' + str(relative))
        base = args.codex_root if relative.parts[0] == '.codex' else args.workspace_root
        destination = base.expanduser().joinpath(*relative.parts[1:])
        for parent in (destination, *destination.parents):
            if parent.is_symlink():
                raise SystemExit('Refusing installation through a symlink: ' + str(destination))
        if destination.exists():
            if destination.is_file() and destination.read_bytes() == data:
                continue
            conflicts.append(str(relative))
        plan.append((source, destination))
    report = {'mode': 'apply' if args.apply else 'plan', 'files_to_copy': len(plan),
              'conflicts': conflicts, 'overwrite_authorized': args.overwrite}
    print(json.dumps(report, indent=2))
    if not args.apply:
        return 0
    if conflicts and not args.overwrite:
        raise SystemExit('Existing files differ; no files copied. Review before using --overwrite.')
    # Preflight all conflicts before copying any file.
    if any(dst.exists() and not dst.is_file() for _, dst in plan):
        raise SystemExit('A destination is not a regular file; no files copied.')
    for source, destination in plan:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
