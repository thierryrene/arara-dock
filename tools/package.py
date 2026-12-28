"""Create a deterministic portable archive without user data or bytecode."""
import hashlib
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
root = Path(__file__).resolve().parents[1]
out = root / 'dist/arara-dock-x11.zip'
out.parent.mkdir(exist_ok=True)
with ZipFile(out, 'w') as z:
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if rel.parts[0] not in ('araradock', 'browser', 'docs', 'tests', 'tools', 'arara-dock',
                                'integrar', 'arara-dock.desktop', 'LICENSE', 'PLANO.md', 'README.md', 'README.en.md',
                                'CHANGELOG.md', 'CONTRIBUTING.md', 'SECURITY.md'):
            continue
        if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc':
            info = ZipInfo('arara-dock/' + rel.as_posix())
            info.external_attr = (0o100755 if p.stat().st_mode & 0o111 else 0o100644) << 16
            z.writestr(info, p.read_bytes(), ZIP_DEFLATED)
print(out.name, hashlib.sha256(out.read_bytes()).hexdigest())
