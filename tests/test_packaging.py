"""Version and the two layouts: a checkout, and the .deb installed under a prefix."""
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from araradock import __version__, integrate

ROOT = Path(__file__).resolve().parents[1]


class Version(unittest.TestCase):
    def test_written_as_three_numbers(self):
        self.assertRegex(__version__, r'^\d+\.\d+\.\d+$')

    def test_command_needs_no_display(self):
        env = {k: v for k, v in os.environ.items() if k not in ('DISPLAY', 'WAYLAND_DISPLAY')}
        done = subprocess.run([str(ROOT / 'arara-dock'), '--version'], env=env, timeout=30,
                              universal_newlines=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual((done.returncode, done.stdout, done.stderr),
                         (0, 'Arara Dock %s\n' % __version__, ''))


class Layouts(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name).resolve()

    def tree(self, root):
        (root / 'browser').mkdir(parents=True)
        (root / 'arara-dock').write_text('')
        (root / 'browser/host').write_text('"""Native Messaging transport."""\n')
        return root

    def packaged(self):
        root = self.tree(self.tmp / 'usr/lib/arara-dock')
        (self.tmp / 'usr/bin').mkdir()
        (self.tmp / 'usr/bin/arara-dock').symlink_to('../lib/arara-dock/arara-dock')
        return root

    def entry(self, root):
        path = self.tmp / 'entry.desktop'
        with patch.object(integrate, 'ROOT', root):
            integrate.shortcut(path, True)
        return path.read_text().splitlines()

    def test_checkout_entry_runs_the_folder(self):
        root = self.tree(self.tmp / 'checkout')
        lines = self.entry(root)
        self.assertIn('Exec="%s"' % (root / 'arara-dock'), lines)
        self.assertIn('Icon=preferences-desktop', lines)
        self.assertIn('Comment=Applications, tabs, music and performance', lines)
        self.assertIn('Comment[pt_BR]=' + integrate.COMMENT, lines)

    def test_packaged_entry_runs_the_command(self):
        lines = self.entry(self.packaged())
        self.assertIn('Exec="%s"' % (self.tmp / 'usr/bin/arara-dock'), lines)
        self.assertIn('Icon=' + integrate.APP_ID, lines)

    def test_another_copy_is_not_taken_for_the_package(self):
        self.packaged()
        other = self.tree(self.tmp / 'usr/lib/outra')  # bin/arara-dock points elsewhere.
        self.assertIsNone(integrate.packaged_launcher(other))

    def test_browser_bridge_in_both_layouts(self):
        for root in (self.tree(self.tmp / 'checkout'), self.packaged()):
            data = self.tmp / ('data-' + root.name)
            with patch.object(integrate, 'ROOT', root), patch.object(integrate, 'DATA', data), \
                    patch.dict(integrate.BROWSERS, Firefox=data / 'hosts'):
                integrate.provider('Firefox', None)
            self.assertEqual((data / 'arara-dock/host-Firefox').read_text(), (root / 'browser/host').read_text())

    # The system entry only exists beside the sources in a checkout or the portable archive.
    @unittest.skipUnless((ROOT / 'arara-dock.desktop').exists(), 'installed tree')
    def test_system_entry_uses_the_same_identity(self):
        text = (ROOT / 'arara-dock.desktop').read_text()
        self.assertEqual(re.findall(r'^(Exec|Icon)=(.*)$', text, re.M),
                         [('Exec', 'arara-dock'), ('Icon', integrate.APP_ID)])
        self.assertEqual(integrate.MENU.name, integrate.APP_ID + '.desktop')


class Archives(unittest.TestCase):
    """A theme or a catalog left out would not fail: the dock would quietly use the default."""
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.palettes = {path.name for path in (ROOT / 'araradock/palettes').glob('*.json')}
        self.assertTrue(self.palettes)
        self.catalogs = {path.parts[-3] for path in (ROOT / 'araradock/locale').glob('*/*/*.mo')}
        self.assertTrue(self.catalogs)
        # Without these the browser would refuse the extension.
        self.messages = {path.relative_to(ROOT).as_posix()
                         for path in (ROOT / 'browser').glob('*/_locales/*/messages.json')}
        self.assertTrue(self.messages)

    @unittest.skipUnless((ROOT / 'tools/build-deb.sh').exists() and shutil.which('dpkg-deb'),
                         'no sources or no dpkg-deb')
    def test_deb_ships_the_themes_and_languages(self):
        build = subprocess.run([str(ROOT / 'tools/build-deb.sh'), str(self.tmp)], check=True,
                               stdout=subprocess.PIPE, universal_newlines=True)
        listing = subprocess.run(['dpkg-deb', '--contents', build.stdout.strip()], check=True,
                                 stdout=subprocess.PIPE, universal_newlines=True).stdout
        found = re.findall(r' \./usr/lib/arara-dock/araradock/palettes/(\S+\.json)$', listing, re.M)
        self.assertEqual(set(found), self.palettes)
        found = re.findall(r' \./usr/lib/arara-dock/araradock/locale/(\w+)/LC_MESSAGES/arara-dock\.mo$',
                           listing, re.M)
        self.assertEqual(set(found), self.catalogs)
        found = re.findall(r' \./usr/lib/arara-dock/(browser/\S+/messages\.json)$', listing, re.M)
        self.assertEqual(set(found), self.messages)
        # Unpacked anywhere, the code finds them beside itself.
        subprocess.run(['dpkg-deb', '-x', build.stdout.strip(), str(self.tmp / 'root')], check=True)
        said = subprocess.run(
            [sys.executable, '-c', 'from araradock import i18n; i18n.use("en"); print(i18n.tr("Fechar"))'],
            cwd=str(self.tmp / 'root/usr/lib/arara-dock'), check=True, stdout=subprocess.PIPE,
            env={'PATH': os.environ['PATH'], 'LANG': 'pt_BR.UTF-8'}, universal_newlines=True).stdout
        self.assertEqual(said, 'Close\n')

    @unittest.skipUnless((ROOT / 'tools/package.py').exists(), 'installed tree')
    def test_portable_archive_ships_the_themes_and_languages(self):
        (self.tmp / 'tools').mkdir()  # It packs the folder it is in, so work on a copy.
        shutil.copy(str(ROOT / 'tools/package.py'), str(self.tmp / 'tools'))
        shutil.copytree(str(ROOT / 'araradock'), str(self.tmp / 'araradock'))
        shutil.copytree(str(ROOT / 'browser'), str(self.tmp / 'browser'))
        subprocess.run([sys.executable, str(self.tmp / 'tools/package.py')], check=True,
                       stdout=subprocess.DEVNULL)
        with ZipFile(self.tmp / 'dist/arara-dock-x11.zip') as archive:
            found = {Path(name).name for name in archive.namelist()
                     if name.startswith('arara-dock/araradock/palettes/')}
            languages = {Path(name).parts[-3] for name in archive.namelist() if name.endswith('.mo')}
            messages = {name.partition('/')[2] for name in archive.namelist()
                        if name.endswith('/messages.json')}
        self.assertEqual((found, languages, messages),
                         (self.palettes, self.catalogs, self.messages))


if __name__ == '__main__':
    unittest.main()
