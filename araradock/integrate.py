"""Per-user integration. Never modify browser preferences, Plank, or system files."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from .i18n import FALLBACK, SOURCE, later, load, tr, use

ROOT = Path(__file__).resolve().parent.parent
APP_ID = 'io.github.thierryrene.AraraDock'
HOME = Path.home()
CONFIG = Path(os.getenv('XDG_CONFIG_HOME') or HOME / '.config')
DATA = Path(os.getenv('XDG_DATA_HOME') or HOME / '.local/share')
MENU = DATA / 'applications/io.github.thierryrene.AraraDock.desktop'
LOGIN = CONFIG / 'autostart/io.github.thierryrene.AraraDock.desktop'
MARKER = 'X-Arara-Managed=true'
COMMENT = later('Aplicativos, guias, música e desempenho')
BROWSERS = {'Firefox': HOME / '.mozilla/native-messaging-hosts',
            'Chrome': CONFIG / 'google-chrome/NativeMessagingHosts',
            'Chromium': CONFIG / 'chromium/NativeMessagingHosts'}


def write(path, text, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf8', dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(text)
            out.close()
            temp.chmod(mode)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def packaged_launcher(root):
    """The command of the .deb layout, <prefix>/bin beside <prefix>/lib/arara-dock; None in a checkout.

    Entries must name that command, not the private copy behind it, so they survive upgrades.
    """
    link = root.parent.parent / 'bin/arara-dock'
    if link.is_symlink() and link.resolve() == (root / 'arara-dock').resolve():
        return link
    return None


def shortcut(path, enabled):
    if path.exists() and MARKER not in path.read_text().splitlines():
        raise ValueError(tr('Já existe um atalho não gerenciado: {path}').format(path=path))
    if not enabled:
        path.unlink(missing_ok=True)
        return
    launcher = packaged_launcher(ROOT)
    exe = str(launcher or ROOT / 'arara-dock')
    # The per user menu entry hides the system one, so it must keep the packaged icon.
    icon = APP_ID if launcher else 'preferences-desktop'
    if any(c in exe for c in '\n"\\$`%'):
        raise ValueError(tr('Mova o Arara para um diretório sem caracteres especiais.'))
    # The menu chooses by the locale of the session, whatever language the dock uses.
    # Without the English catalog both lines are Portuguese: no reason to refuse the entry.
    english = load(FALLBACK)[1].gettext(COMMENT)
    write(path, f"""[Desktop Entry]
Type=Application
Name=Arara Dock
Comment={english}
Comment[{SOURCE}]={COMMENT}
Exec="{exe}"
Icon={icon}
Terminal=false
Categories=Utility;
{MARKER}
""")


def provider(browser, extension, remove=False):
    target = DATA / 'arara-dock' / ('host-' + browser)
    manifest = BROWSERS[browser] / 'io.github.thierryrene.araradock.tabs.json'
    if manifest.exists() and json.loads(manifest.read_text()).get('path') != str(target):
        raise ValueError(tr('Outro host já ocupa esse nome.'))
    if target.exists() and 'Native Messaging transport.' not in target.read_text():
        raise ValueError(tr('Destino já ocupado.'))
    if remove:
        manifest.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        return
    doc = dict(name='io.github.thierryrene.araradock.tabs', description='Arara Dock', type='stdio', path=str(target))
    if browser == 'Firefox':
        doc['allowed_extensions'] = ['tabs@araradock.local']
    else:
        if not re.fullmatch('[a-p]{32}', extension or ''):
            raise ValueError(tr('Informe o ID da extensão Arara exibido pelo navegador.'))
        doc['allowed_origins'] = ['chrome-extension://' + extension + '/']
    write(target, (ROOT / 'browser/host').read_text(), 0o700)
    write(manifest, json.dumps(doc, indent=2), 0o600)


def uninstall():
    """Remove all of Arara's files; a foreign or damaged one is reported, not a stop."""
    errors = []
    steps = [(p.name, lambda p=p: shortcut(p, False)) for p in (MENU, LOGIN)]
    steps += [(name, lambda name=name: provider(name, None, True)) for name in BROWSERS]
    for label, step in steps:
        try:
            step()
        except (OSError, ValueError, AttributeError) as exc:  # AttributeError: not an object
            errors.append(f'{label}: {exc}')
    if errors:
        raise ValueError('\n'.join(errors))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['menu', 'login', 'no-login', 'uninstall', *BROWSERS])
    parser.add_argument('id', nargs='?')
    args = parser.parse_args()
    use()
    try:
        if args.action in BROWSERS:
            provider(args.action, args.id)
        elif args.action == 'uninstall':
            uninstall()
        else:
            shortcut(MENU if args.action == 'menu' else LOGIN, args.action != 'no-login')
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
    print(tr('Integração atualizada: {action}').format(action=args.action))
