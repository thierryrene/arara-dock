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


def copy_files(tree, *names):
    for name in names:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(str(ROOT / name), str(tree / name))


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
        tree = self.tmp / 'tree'  # A copy without git: what is expected is also read from the folder.
        for name in ('araradock', 'browser'):
            shutil.copytree(str(ROOT / name), str(tree / name))
        copy_files(tree, 'tools/build-deb.sh', 'docs/assets/logo.svg', 'arara-dock', 'integrar',
                   'arara-dock.desktop', 'LICENSE')
        build = subprocess.run([str(tree / 'tools/build-deb.sh'), str(self.tmp)], check=True,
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
        # An empty argument is the default folder, not the current one.
        subprocess.run([sys.executable, str(self.tmp / 'tools/package.py'), ''], check=True,
                       cwd=str(self.tmp), stdout=subprocess.DEVNULL)
        with ZipFile(self.tmp / ('dist/arara-dock-%s-x11.zip' % __version__)) as archive:
            found = {Path(name).name for name in archive.namelist()
                     if name.startswith('arara-dock/araradock/palettes/')}
            languages = {Path(name).parts[-3] for name in archive.namelist() if name.endswith('.mo')}
            messages = {name.partition('/')[2] for name in archive.namelist()
                        if name.endswith('/messages.json')}
        self.assertEqual((found, languages, messages),
                         (self.palettes, self.catalogs, self.messages))


@unittest.skipUnless((ROOT / 'tools/package.py').exists() and shutil.which('git'), 'installed tree or no git')
class UsedCheckout(unittest.TestCase):
    """Built where somebody works: what git does not track stays out of both archives."""
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name).resolve()
        self.tree = self.tmp / 'tree'
        # Named one by one: the folder the tests run in may have strays of its own.
        copy_files(self.tree, 'araradock/__init__.py', 'araradock/dock.py', 'browser/host',
                   'docs/assets/logo.svg', 'tools/build-deb.sh', 'tools/package.py', 'arara-dock',
                   'integrar', 'arara-dock.desktop', 'LICENSE')
        # Not the environment of the caller: in a git hook, GIT_DIR names the real repository.
        self.env = {'PATH': os.environ['PATH'], 'HOME': str(self.tmp)}
        # The index is enough for git ls-files, so no commit and no identity.
        self.run_in_tree('git', 'init', '-q')
        self.run_in_tree('git', 'add', '.')

    def run_in_tree(self, *command):
        return subprocess.run(command, cwd=str(self.tree), env=self.env, check=True,
                              stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()

    def dirty(self):
        (self.tree / '.gitignore').write_text('*.log\n')
        for name in ('araradock/note.txt', 'araradock/debug.log', 'araradock/dock.py.orig', 'araradock/.hidden',
                     'browser/screen.png', 'browser/a "quoted" é.txt', 'docs/note.md', 'tools/package.py~',
                     'araradock/__pycache__/dock.cpython-38.pyc'):
            path = self.tree / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b'stray')

    def zip(self, name):
        said = self.run_in_tree(sys.executable, 'tools/package.py', str(self.tmp / name))
        archive = 'arara-dock-%s-x11.zip' % __version__
        self.assertEqual(said.split()[0], archive)
        self.assertEqual([path.name for path in (self.tmp / name).iterdir()], [archive])
        return self.tmp / name / archive

    def deb(self, name):
        return Path(self.run_in_tree('tools/build-deb.sh', str(self.tmp / name)))

    def unpacked(self, name):
        root = self.tmp / (name + '-root')
        subprocess.run(['dpkg-deb', '-x', str(self.deb(name)), str(root)], check=True)
        return root / 'usr/lib/arara-dock'

    def test_portable_archive(self):
        clean = self.zip('clean').read_bytes()
        self.dirty()
        self.assertEqual(self.zip('used').read_bytes(), clean)
        self.assertFalse((self.tree / 'dist').exists())

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'no dpkg-deb')
    def test_deb(self):
        clean = self.deb('clean').read_bytes()
        self.dirty()
        self.assertEqual(self.deb('used').read_bytes(), clean)

    def test_ignores_another_repository_named_in_the_environment(self):
        clean = self.zip('clean').read_bytes()
        package = self.deb('clean').read_bytes() if shutil.which('dpkg-deb') else None
        self.dirty()
        other = self.tmp / 'other'
        (other / 'araradock').mkdir(parents=True)
        (other / 'araradock/dock.py').write_text('')
        for command in (['init', '-q'], ['add', '.']):
            subprocess.run(['git', *command], cwd=str(other), env=self.env, check=True)
        self.env['GIT_DIR'] = str(other / '.git')
        self.assertEqual(self.zip('used').read_bytes(), clean)
        if package:
            self.assertEqual(self.deb('used').read_bytes(), package)

    def test_stops_when_git_cannot_read_the_checkout(self):
        self.dirty()
        (self.tree / '.git/index').write_bytes(b'damaged')
        for command in ([sys.executable, 'tools/package.py'], ['tools/build-deb.sh']):
            done = subprocess.run([*command, str(self.tmp / 'out')], cwd=str(self.tree), env=self.env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
            with self.subTest(command=command):
                self.assertEqual((done.returncode, done.stdout), (1, ''))
                self.assertIn('git does not list the files of this checkout', done.stderr)
        self.assertEqual(list((self.tmp / 'out').iterdir()), [])

    def test_a_checkout_without_the_git_command_uses_the_folder(self):
        commands = self.tmp / 'bin'
        commands.mkdir()
        for path in Path('/usr/bin').iterdir():
            if path.name != 'git':
                (commands / path.name).symlink_to(path)
        self.env['PATH'] = str(commands)
        (self.tree / 'araradock/new.json').write_text('{}\n')
        with ZipFile(self.zip('folder')) as archive:
            self.assertIn('arara-dock/araradock/new.json', archive.namelist())
        if shutil.which('dpkg-deb'):
            self.assertTrue((self.unpacked('folder') / 'araradock/new.json').exists())

    def test_tracked_files_enter_as_they_are_on_disk(self):
        (self.tree / 'docs/extra é.md').write_text('added\n')
        self.run_in_tree('git', 'add', 'docs')
        (self.tree / 'LICENSE').write_text('changed\n')
        if shutil.which('dpkg-deb'):
            (self.tree / 'araradock/extra é.json').write_text('{}\n')
            self.run_in_tree('git', 'add', 'araradock')
            (self.tree / 'araradock/dock.py').write_text('changed\n')
            lib = self.unpacked('package')
            self.assertTrue((lib / 'araradock/extra é.json').exists())
            self.assertEqual((lib / 'araradock/dock.py').read_text(), 'changed\n')
        (self.tree / 'integrar').unlink()
        with ZipFile(self.zip('changed')) as archive:
            self.assertEqual(archive.read('arara-dock/LICENSE'), b'changed\n')
            self.assertIn('arara-dock/docs/extra é.md', archive.namelist())
            self.assertNotIn('arara-dock/integrar', archive.namelist())

    def test_without_a_checkout_the_folder_is_the_list(self):
        shutil.rmtree(str(self.tree / '.git'))
        (self.tree / 'docs/new.md').write_text('new\n')
        (self.tree / 'araradock/new.json').write_text('{}\n')
        if shutil.which('dpkg-deb'):
            self.assertTrue((self.unpacked('package') / 'araradock/new.json').exists())
        with ZipFile(self.zip('folder')) as archive:
            self.assertIn('arara-dock/docs/new.md', archive.namelist())
            self.assertIn('arara-dock/araradock/__init__.py', archive.namelist())
        self.run_in_tree(sys.executable, 'tools/package.py', 'docs')
        name = 'docs/arara-dock-%s-x11.zip' % __version__
        with ZipFile(self.tree / name) as archive:
            self.assertNotIn('arara-dock/' + name, archive.namelist())


@unittest.skipUnless((ROOT / 'tools/build-deb.sh').exists() and shutil.which('dpkg-deb'),
                     'no sources or no dpkg-deb')
class MaintainerScripts(unittest.TestCase):
    """The bytecode of the installed package, made and removed by postinst and prerm.

    dpkg names another root folder in DPKG_ROOT, so no test needs root or touches the system.
    """
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.tmp = Path(folder.name).resolve()
        cls.deb = subprocess.run([str(ROOT / 'tools/build-deb.sh'), str(cls.tmp)], check=True,
                                 stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()

    def setUp(self):
        folder = TemporaryDirectory(dir=str(self.tmp))
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / 'root'
        self.lib = self.root / 'usr/lib/arara-dock'
        self.init = self.lib / 'araradock/__init__.py'

    def unpack(self):
        subprocess.run(['dpkg-deb', '-R', self.deb, str(self.root)], check=True)

    def script(self, name, *args):
        done = subprocess.run([str(self.root / 'DEBIAN' / name), *args], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True,
                              env={'PATH': os.environ['PATH'], 'DPKG_ROOT': str(self.root)})
        self.assertEqual(done.returncode, 0, done.stdout)
        return done.stdout

    def modules(self):
        return {path.relative_to(self.lib).with_suffix('') for path in self.lib.rglob('*.py')}

    def compiled(self):
        return {path.parent.parent.relative_to(self.lib) / path.name.split('.')[0]
                for path in self.lib.rglob('*.pyc')}

    def test_only_these_two_scripts_and_no_bytecode_inside(self):
        self.unpack()
        control = {path.name: path.stat().st_mode & 0o777 for path in (self.root / 'DEBIAN').iterdir()}
        self.assertEqual(control, dict(control=0o644, md5sums=0o644, postinst=0o755, prerm=0o755))
        # Imported by the code; without it here, it would only arrive through another package.
        self.assertRegex((self.root / 'DEBIAN/control').read_text(), r'(?m)^Depends: .*\bgir1\.2-gdkpixbuf-2\.0,')
        for name in ('postinst', 'prerm'):
            subprocess.run(['sh', '-n', str(self.root / 'DEBIAN' / name)], check=True)
        self.assertTrue(self.modules())
        self.assertEqual(self.compiled(), set())
        self.assertEqual(list(self.root.rglob('__pycache__')), [])

    def test_recommends_what_the_dock_can_do_without(self):
        """Without libXtst, the grid button opens only the overview on GNOME Shell 41 or later."""
        def field(name):
            said = subprocess.run(['dpkg-deb', '--field', self.deb, name], check=True,
                                  stdout=subprocess.PIPE, universal_newlines=True).stdout
            return said.strip().split(', ')
        self.assertEqual(field('Recommends'),
                         ['ca-certificates', 'libpulse-mainloop-glib0', 'libxtst6'])
        self.assertNotIn('libxtst6', field('Depends'))

    def test_compiles_every_module_and_removes_all_of_it(self):
        self.unpack()
        before = sorted(self.root.rglob('*'))
        self.assertEqual(self.script('postinst', 'configure', ''), '')
        self.assertEqual(self.compiled(), self.modules())
        # Left by the Python the system had before a distribution upgrade.
        (self.init.parent / '__pycache__/dock.cpython-30.pyc').write_bytes(b'')
        self.script('prerm', 'remove')
        self.assertEqual(sorted(self.root.rglob('*')), before)

    def rtupdate(self, *args):
        hook = self.root / 'usr/share/python3/runtime.d/arara-dock.rtupdate'
        # Run directly, as python3 does, which skips a hook that is not executable.
        done = subprocess.run([str(hook), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True,
                              env={'PATH': os.environ['PATH'], 'DPKG_ROOT': str(self.root)})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_another_default_python_compiles_again(self):
        self.unpack()
        cache = self.init.parent / '__pycache__'
        cache.mkdir()
        old = cache / 'dock.cpython-30.pyc'
        old.write_bytes(b'')
        self.rtupdate('post-rtupdate', 'python3.0', sys.executable)
        self.assertEqual(list(self.lib.rglob('*.pyc')), [old])
        self.rtupdate('rtupdate', 'python3.0', sys.executable)
        self.assertFalse(old.exists())
        self.assertEqual(self.compiled(), self.modules())
        # Failing here would leave python3 itself half configured.
        self.rtupdate('rtupdate', 'python3.0', 'python-that-is-not-here')
        shutil.rmtree(str(self.lib))
        self.rtupdate('rtupdate', 'python3.0', sys.executable)

    def test_a_module_that_does_not_compile_is_not_fatal(self):
        self.unpack()
        (self.lib / 'araradock/newer.py').write_text('match = = 1\n')
        self.assertIn('newer.py', self.script('postinst', 'configure', ''))
        self.assertEqual(self.modules() - self.compiled(), {Path('araradock/newer')})

    def test_removal_survives_a_missing_folder(self):
        self.unpack()
        shutil.rmtree(str(self.lib))
        self.script('prerm', 'remove')

    def dpkg(self, *args):
        done = subprocess.run(
            ['fakeroot', 'dpkg', '--root=' + str(self.root), '--log=/dev/null',
             '--force-script-chrootless', '--force-bad-path', '--force-depends', *args],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(done.returncode, 0, done.stdout)

    def version(self):
        return subprocess.run([sys.executable, str(self.lib / 'arara-dock'), '--version'], check=True,
                              stdout=subprocess.PIPE, universal_newlines=True).stdout.split()[-1]

    @unittest.skipUnless(shutil.which('dpkg') and shutil.which('fakeroot'), 'no dpkg or no fakeroot')
    def test_dpkg_installs_upgrades_and_removes(self):
        """The real dpkg, on an empty folder with its own database."""
        (self.root / 'var/lib/dpkg/updates').mkdir(parents=True)
        (self.root / 'var/lib/dpkg/info').mkdir()
        (self.root / 'var/lib/dpkg/status').write_text('')
        self.dpkg('--install', self.deb)
        self.assertEqual(self.compiled(), self.modules())
        self.assertEqual(self.version(), __version__)

        # Same size and timestamp, as every build gives: stale bytecode would pass for current.
        following = re.sub(r'\d', '9', __version__)
        tree = self.root.parent / 'following'
        subprocess.run(['dpkg-deb', '-R', self.deb, str(tree)], check=True)
        for path, old in ((tree / 'usr/lib/arara-dock/araradock/__init__.py', "'%s'"),
                          (tree / 'DEBIAN/control', 'Version: %s\n')):
            times = path.stat()
            text = path.read_text()
            self.assertIn(old % __version__, text)
            path.write_text(text.replace(old % __version__, old % following))
            os.utime(str(path), ns=(times.st_atime_ns, times.st_mtime_ns))
        subprocess.run(['dpkg-deb', '-b', str(tree), str(tree) + '.deb'], check=True,
                       stdout=subprocess.DEVNULL)
        self.dpkg('--install', str(tree) + '.deb')
        self.assertEqual(self.compiled(), self.modules())
        self.assertEqual(self.version(), following)

        self.dpkg('--remove', 'arara-dock')
        self.assertEqual([path for path in self.root.rglob('*') if 'arara' in path.name.lower()], [])


class StartCheck(unittest.TestCase):
    """The start of the installed dock in CI, here with stand-ins for the dock and the X server."""
    def start(self, dock, window):
        with TemporaryDirectory() as folder:
            for name, body in (('arara-dock', dock), ('xwininfo', window)):
                path = Path(folder) / name
                path.write_text('#!/bin/sh\n%s\n' % body)
                path.chmod(0o755)
            done = subprocess.run(['sh', str(ROOT / 'tests/start.sh')], timeout=30,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                                  env={'PATH': folder + ':' + os.environ['PATH'], 'ARARA_SECONDS': '.3'})
        return done.returncode, done.stdout.splitlines()[-1]

    def test_wants_the_bar_on_the_screen(self):
        shown = '[ "$*" = "-name Arara Dock" ] && echo "  Map State: IsViewable"'
        self.assertEqual(self.start('exec sleep 60', shown), (0, 'the bar is on the screen'))

    def test_refuses_a_dock_without_a_bar(self):
        missing = 'echo "xwininfo: error: No window with name Arara Dock exists!" >&2; exit 1'
        for dock, window, code in (('exec sleep 60', missing, 137), ('exit 3', missing, 3),
                                   ('exec sleep 60', 'echo "  Map State: IsUnMapped"', 137)):
            with self.subTest(dock=dock, window=window):
                self.assertEqual(self.start(dock, window), (
                    1, 'no bar on the screen (the dock ended with code %d)' % code))


@unittest.skipUnless((ROOT / 'tools/check-release.sh').exists() and shutil.which('git'),
                     'installed tree or no git')
class ReleaseCheck(unittest.TestCase):
    """What the release workflow asks of a tag before it builds anything."""
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        for name in ('tools', 'araradock', 'docs'):
            (self.tmp / name).mkdir()
        shutil.copy(str(ROOT / 'tools/check-release.sh'), str(self.tmp / 'tools'))
        shutil.copy(str(ROOT / 'araradock/__init__.py'), str(self.tmp / 'araradock'))
        self.notes = 'docs/RELEASE-v%s.md' % __version__
        (self.tmp / self.notes).write_text('Notes\n')
        (self.tmp / 'CHANGELOG.md').write_text('## [%s] - 2026-12-31\n' % __version__)
        # Not the environment of the caller: in a git hook, GIT_DIR names the real repository.
        self.env = {'PATH': os.environ['PATH'], 'HOME': str(self.tmp)}
        self.git('init', '-q')
        self.git('add', '.')

    def git(self, *arguments):
        subprocess.run(['git', *arguments], cwd=str(self.tmp), env=self.env, check=True)

    def run_check(self, *arguments):
        return subprocess.run([str(self.tmp / 'tools/check-release.sh'), *arguments], env=self.env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def check(self, tag):
        done = self.run_check(tag)
        return done.returncode, done.stdout.strip()

    def test_names_the_notes_of_the_tag(self):
        self.assertEqual(self.check('v' + __version__), (0, self.notes))

    def test_without_a_tag_shows_the_usage(self):
        for args in ((), ('',), ('v' + __version__, '')):
            done = self.run_check(*args)
            with self.subTest(args=args):
                self.assertEqual((done.returncode, done.stdout, done.stderr),
                                 (1, '', 'check-release: usage: tools/check-release.sh v<version>\n'))

    def test_refuses_another_version(self):
        for tag in (__version__, 'v%s.1' % __version__, 'v'):
            self.assertEqual(self.check(tag), (1, ''))

    def test_refuses_without_notes_or_a_dated_changelog(self):
        dated = '## [%s] - ' % __version__
        for heading in ('## [Unreleased]', dated, dated + 'Unreleased', dated + '2026-12',
                        dated.replace('.', '0') + '2026-12-31'):
            (self.tmp / 'CHANGELOG.md').write_text(heading + '\n')
            with self.subTest(heading=heading):
                self.assertEqual(self.check('v' + __version__), (1, ''))
        (self.tmp / 'CHANGELOG.md').write_text('## [%s] - 2026-12-31\n' % __version__)
        (self.tmp / self.notes).unlink()
        self.assertEqual(self.check('v' + __version__), (1, ''))

    def test_refuses_what_is_still_to_be_settled(self):
        mark = '<!-- TODO-%s -->' % __version__
        (self.tmp / 'stray.md').write_text(mark)  # Not in git, so not in the release.
        (self.tmp / 'PLANO.md').write_text('<!-- TODO-%s -->\n' % __version__.replace('.', 'x'))
        self.git('add', 'PLANO.md')
        self.assertEqual(self.check('v' + __version__), (0, self.notes))
        for name in (self.notes, 'CHANGELOG.md', 'PLANO.md'):
            path = self.tmp / name
            before = path.read_text()
            path.write_text(before + '53 MiB ' + mark + '\n')
            done = self.run_check('v' + __version__)
            path.write_text(before)
            with self.subTest(name=name):
                self.assertEqual((done.returncode, done.stdout), (1, ''))
                self.assertIn(name + ':2:53 MiB', done.stderr)
                self.assertIn('check-release: TODO-%s is still' % __version__, done.stderr)

    def test_refuses_where_git_cannot_search(self):
        shutil.rmtree(str(self.tmp / '.git'))
        done = self.run_check('v' + __version__)
        self.assertEqual((done.returncode, done.stdout), (1, ''))
        self.assertIn('check-release: git cannot search this checkout', done.stderr)


if __name__ == '__main__':
    unittest.main()
