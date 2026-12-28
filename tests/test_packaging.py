"""Version and the two layouts: a checkout, and the .deb installed under a prefix."""
import os
import re
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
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


if __name__ == '__main__':
    unittest.main()
