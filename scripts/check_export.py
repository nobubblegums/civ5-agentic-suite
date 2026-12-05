#!/usr/bin/env python3
"""Check export integrity, private-data patterns, sizes, and local Markdown links."""

import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 1024 * 1024
FORBIDDEN_PARTS = {'.system', 'sessions', 'archived_sessions', 'shell_snapshots',
                   'node_modules', '.venv', 'handoffs', 'dirty-wip', 'packages'}
FORBIDDEN_SUFFIXES = {'.db', '.sqlite', '.sqlite3', '.zip', '.dmp', '.dll', '.exe', '.jsonl'}
PATTERNS = {
    'personal home path': re.compile(r'/home/[A-Za-z0-9_.-]+/|/Users/[A-Za-z0-9_.-]+/|[A-Za-z]:[\\/](?:Users|Documents and Settings)[\\/](?!\.\.\.|<)[A-Za-z0-9_.-]+'),
    'private key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'credential format': re.compile(r'\bgh[pousr]_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}|\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}|\bAKIA[A-Z0-9]{16}\b'),
    'account metadata': re.compile(r'"(?:creator_user_id|creator_account_id)"\s*:\s*"[^"\n]+"'),
    'email address': re.compile(r'\b[A-Za-z0-9._%+-]+@(?!users\.noreply\.github\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'),
}


def main():
    problems = []
    manifest = json.loads((ROOT / 'EXPORT_MANIFEST.json').read_text())
    seen = set()
    for record in manifest['files']:
        name = record['path']
        path = ROOT / name
        if name in seen or Path(name).is_absolute() or '..' in Path(name).parts:
            problems.append('Unsafe/duplicate manifest path: ' + name)
            continue
        seen.add(name)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != record['export_sha256']:
            problems.append('Manifest mismatch: ' + name)
    files = []
    for path in sorted(ROOT.rglob('*')):
        relative = path.relative_to(ROOT)
        if any(part in {'.git', '__pycache__', '.pytest_cache'} for part in relative.parts):
            continue
        if path.is_symlink():
            problems.append('Symlink: ' + str(relative))
            continue
        if not path.is_file():
            continue
        files.append(path)
        if set(relative.parts) & FORBIDDEN_PARTS or path.suffix.lower() in FORBIDDEN_SUFFIXES or ':Zone.Identifier' in path.name or path.name in {'auth.json', 'relay.json', 'token', 'config.toml'}:
            problems.append('Excluded artifact: ' + str(relative))
        data = path.read_bytes()
        if len(data) > MAX_BYTES:
            problems.append('File exceeds 1 MiB export budget: ' + str(relative))
        if b'\0' in data[:8192]:
            problems.append('Binary data: ' + str(relative))
            continue
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            problems.append('Non-UTF-8 file: ' + str(relative))
            continue
        for label, pattern in PATTERNS.items():
            if pattern.search(text):
                problems.append(label + ': ' + str(relative))
        if path.suffix == '.json':
            try:
                json.loads(text)
            except ValueError:
                problems.append('Invalid JSON: ' + str(relative))
        if path.suffix != '.md':
            continue
        for match in re.finditer(r'\]\((<[^>]+>|[^)\s]+)\)', text):
            target = match.group(1).strip('<>')
            if target.startswith('#') or re.match(r'[A-Za-z][A-Za-z0-9+.-]*:', target):
                continue
            target = unquote(target.split('#', 1)[0])
            target = re.sub(r':\d+$', '', target)
            if target.startswith(('~/', '/')):
                problems.append('Machine-local Markdown link: ' + str(relative))
            elif not (path.parent / target).exists():
                problems.append('Broken link: ' + str(relative) + ' -> ' + target)
    print(json.dumps({'status': 'FAIL' if problems else 'PASS', 'files': len(files),
                      'bytes': sum(p.stat().st_size for p in files), 'problems': problems}, indent=2))
    return bool(problems)


if __name__ == '__main__':
    raise SystemExit(main())
