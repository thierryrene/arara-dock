"""Create a deterministic portable archive without user data or bytecode.

Usage: tools/package.py [output-directory]
"""
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
root = Path(__file__).resolve().parents[1]


def tracked():
    """Paths git knows here; empty without git or outside a checkout, as in the extracted zip."""
    # These may name another repository.
    env = {k: v for k, v in os.environ.items() if k not in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE')}
    try:
        done = subprocess.run(['git', 'ls-files', '-z'], cwd=str(root), env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL)
    except OSError:
        return set()
    found = set(os.fsdecode(done.stdout).split('\0')) - {''} if done.returncode == 0 else set()
    # Another owner or a damaged index: going through the folder would let the strays in.
    if not found and (root / '.git').exists():
        sys.exit('package: git does not list the files of this checkout; see git status')
    return found


# Read, not imported: an import would leave bytecode in the tree.
version = re.search(r"^__version__ = '(.+)'$", (root / 'araradock/__init__.py').read_text(encoding='utf-8'), re.M)
if not version:
    sys.exit('No version in araradock/__init__.py')
out = Path(''.join(sys.argv[1:2]) or root / 'dist')  # Empty means the default, as in build-deb.sh.
out.mkdir(parents=True, exist_ok=True)
out = out / ('arara-dock-%s-x11.zip' % version.group(1))
# A used checkout has notes, backups and pictures of its own; only what git knows is published.
known = tracked()
with ZipFile(out, 'w') as z:
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if rel.parts[0] not in ('araradock', 'browser', 'docs', 'tests', 'tools', 'arara-dock',
                                'integrar', 'arara-dock.desktop', 'LICENSE', 'PLANO.md', 'README.md', 'README.en.md',
                                'CHANGELOG.md', 'CONTRIBUTING.md', 'SECURITY.md'):
            continue
        if known and rel.as_posix() not in known:
            continue
        if p.resolve() == out.resolve():  # Without git, an output folder in the tree is packed too.
            continue
        if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc':
            info = ZipInfo('arara-dock/' + rel.as_posix())
            info.external_attr = (0o100755 if p.stat().st_mode & 0o111 else 0o100644) << 16
            z.writestr(info, p.read_bytes(), ZIP_DEFLATED)
print(out.name, hashlib.sha256(out.read_bytes()).hexdigest())
