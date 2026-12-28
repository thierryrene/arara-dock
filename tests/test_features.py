import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from gi.repository import GLib
from araradock.core import Monitor, Alert, validate, overlaps, should_hide
from araradock.covers import COVER, download
from araradock.tabs import family, parse
from araradock import integrate
from araradock.media import PREFIX, Player


@unittest.skipIf(shutil.which('xvfb-run') or not shutil.which('dbus-run-session'),
                 'check-ui.sh only takes an outside display without xvfb-run')
class NestedDisplayGuard(unittest.TestCase):
    def refusal(self, display):
        """Stubs stand in for the X tools: no server is ever contacted."""
        with TemporaryDirectory() as folder:
            for name, body in (('xdpyinfo', 'exit 0'), ('xprop', 'echo "window id # 0x1"'),
                               ('dbus-run-session', 'echo reached-suite')):
                stub = Path(folder) / name
                stub.write_text('#!/bin/sh\n%s\n' % body)
                stub.chmod(0o755)
            env = dict(os.environ, ARARA_DISPLAY=display, PATH=folder + os.pathsep + os.environ['PATH'])
            env.pop('DISPLAY', None)
            done = subprocess.run(['sh', 'tests/check-ui.sh'], env=env, universal_newlines=True,
                                  cwd=str(Path(__file__).resolve().parents[1]), timeout=30,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertNotEqual(done.returncode, 0)
        self.assertNotIn('reached-suite', done.stdout)
        return done.stderr

    def test_display_must_be_written_canonically(self):
        for display in (':0987', ':+987', '987', ':'):
            self.assertIn('must look like :N', self.refusal(display))

    def test_display_with_a_window_manager_is_refused(self):
        self.assertIn('already has a window manager', self.refusal(':987'))


class Features(unittest.TestCase):
    def test_old_settings(self):
        data = validate({'pins':['demo.desktop'], 'theme':'oceano'})
        self.assertEqual(data['pins'], ['demo.desktop'])
        self.assertEqual(data['theme'], 'oceano')
        self.assertFalse(data['tabs'] or data['remote'] or data['alerts'])

    def test_profiles(self):
        self.assertEqual(validate({'profiles':{'A':{'edge':'top'}}})['profiles']['A']['edge'], 'top')
        for invalid in ({'monitor':True}, {'monitor':-2}, {'profiles':{'A':{'zoom':500}}},
                        {'profiles':{'A':{'tabs':True}}}, {'titles':'yes'}):
            with self.assertRaises(ValueError):
                validate(invalid)

    def test_corner_profiles(self):
        self.assertEqual(validate({'theme':'vidro'})['corners'], 12)
        for radius in (4, 12, 20, 28):
            profile = {'home':{'corners':radius}}
            data = validate({'profiles':profile, 'corners':radius})
            self.assertEqual(data['profiles'], profile)
            self.assertEqual(data['corners'], radius)
        for bad in (True, -1, '12', 12.0, 100):
            with self.assertRaises(ValueError):
                validate({'corners':bad})
            with self.assertRaises(ValueError):
                validate({'profiles':{'home':{'corners':bad}}})

    def test_visibility(self):
        self.assertFalse(overlaps((-20,0,20,20), (0,0,100,100)))
        self.assertTrue(overlaps((30,40,40,20), (40,30,100,100)))
        self.assertTrue(should_hide('smart', False, True, False, False))
        self.assertFalse(should_hide('smart', False, True, True, False))
        self.assertFalse(should_hide('auto', False, True, False, True))
        self.assertTrue(should_hide('none', True, False, True, False))

    def test_alert_hysteresis(self):
        alarm = Alert(90)
        self.assertEqual([i for i,x in enumerate([91,None,90,91,92,99,89,92,99,98,80,90,90,90])
                          if alarm.push(x)], [4,13])

    def test_linux(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'pressure').mkdir()
            (root/'pressure/memory').write_text('some avg10=1.50 avg60=0.30 total=8000')
            (root/'meminfo').write_text('MemTotal: 100 kB\nMemAvailable: 25 kB\nSwapFree: 20 kB\nSwapTotal: 80 kB')
            m = Monitor(root)
            for i in (1,2):
                (root/'stat').write_text(f'cpu {i} 0 0 {i}\ncpu0 {i} 0 0 0\ncpu3 0 0 0 {i}')
                m.sample()
            self.assertEqual((m.swap, m.pressure, m.cores), ((60,80), 1.5, {0:100,3:0}))
            (root/'stat').write_text('cpu 5 0 0 4\ncpu0 5 0 0 0')
            m.sample()
            self.assertNotIn(3, m.cores)

    def test_summary_avoids_detailed_reads(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'stat').write_text('cpu 1 0 0 3\ncpu0 1 0 0 3')
            (root/'meminfo').write_text('MemTotal: 200 kB\nMemAvailable: 20 kB')
            m = Monitor(root)
            with patch.object(m, 'extra') as extra, patch('araradock.core.read_cores') as cores:
                m.sample(details=False)
                extra.assert_not_called()
                cores.assert_not_called()
            m.open_details()
            self.assertEqual((len(m.cpu), len(m.ram)), (1, 1))
            (root/'stat').write_text('cpu 3 0 0 5\ncpu0 3 0 0 5')
            m.sample(details=True)
            self.assertEqual(m.cores, {0:50})
            self.assertEqual(m.cpu[-1], 50)
            self.assertEqual(m.ram[-1], 90)

    def test_provider(self):
        self.assertIsNone(family('chrome-helper'))
        self.assertEqual(family('google-chrome.desktop'), 'Chrome')
        self.assertEqual(family('firefox_firefox.desktop'), 'Firefox')
        self.assertEqual(family('chromium-browser'), 'Chromium')
        row = dict(title='abc', id=3, window=8, private=False)
        self.assertEqual(parse([row, dict(row,private=True), dict(row,id=-1), None]),
                         [(8,3,'abc',False,False)])
        self.assertEqual(parse([{'title':'secret','window':3,'id':7}]), [])

    def test_stale_position_is_asked_again(self):
        calls = []
        proxy = Mock()
        proxy.get_name.return_value = PREFIX + 'demo'
        proxy.call.side_effect = lambda *args: calls.append(args[-1])
        proxy.call_finish.side_effect = lambda result: GLib.Variant('(v)', (GLib.Variant('x', result),))
        player, ready = Player(proxy, Mock(), Mock()), Mock()
        player.sync_position(ready)
        player.updated(proxy, GLib.Variant('a{sv}', {'PlaybackStatus': GLib.Variant('s', 'Playing')}), [])
        player.sync_position(ready)  # Still one in flight.
        self.assertEqual(len(calls), 1)
        calls[0](proxy, 1000000)
        self.assertEqual((len(calls), player.position), (2, None))
        calls[1](proxy, 2000000)
        self.assertEqual(player.position, 2)
        ready.assert_called_once_with(player)
        player.sync_position()
        player.close()
        calls[2](proxy, 3000000)
        self.assertEqual(len(calls), 3)

    def test_image_allowlist(self):
        valid = 'https://i.scdn.co/image/0123456789abc'
        self.assertTrue(COVER.fullmatch(valid))
        for url in ('http://localhost/image/12345678', valid+'?q=1', 'file:///tmp/foo',
                    'https://i.scdn.co.example.org/image/12345678'):
            self.assertIsNone(download(url))

    def test_menu_and_host(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            menu = path/'arara.desktop'
            integrate.shortcut(menu, True)
            self.assertTrue(menu.exists())
            integrate.shortcut(menu, False)
            self.assertFalse(menu.exists())
            menu.write_text('unrelated')
            with self.assertRaises(ValueError):
                integrate.shortcut(menu, False)
            with patch.object(integrate, 'DATA', path), patch.dict(integrate.BROWSERS, Chrome=path):
                with self.assertRaises(ValueError):
                    integrate.provider('Chrome','*')
                integrate.provider('Chrome','a'*32)
                manifest = path/'io.github.thierryrene.araradock.tabs.json'
                self.assertEqual(json.loads(manifest.read_text())['allowed_origins'],
                                 ['chrome-extension://'+'a'*32+'/'])
                integrate.provider('Chrome',None,True)
                self.assertFalse(manifest.exists())

    def test_uninstall_continues_past_foreign_manifests(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            browsers = {name: path/name for name in integrate.BROWSERS}
            with patch.object(integrate, 'DATA', path), patch.object(integrate, 'MENU', path/'menu'), \
                    patch.object(integrate, 'LOGIN', path/'login'), \
                    patch.dict(integrate.BROWSERS, browsers):
                integrate.shortcut(integrate.MENU, True)
                integrate.provider('Chrome', 'a'*32)
                for name, text in (('Firefox', '{"path": "/outro/host"}'), ('Chromium', '[]')):
                    browsers[name].mkdir()
                    (browsers[name]/'io.github.thierryrene.araradock.tabs.json').write_text(text)
                with self.assertRaisesRegex(ValueError, '(?s)Firefox: .*Chromium: '):
                    integrate.uninstall()
                self.assertFalse(integrate.MENU.exists())
                self.assertFalse((browsers['Chrome']/'io.github.thierryrene.araradock.tabs.json').exists())
                self.assertFalse((path/'arara-dock'/'host-Chrome').exists())
                for name in ('Firefox', 'Chromium'):
                    self.assertTrue((browsers[name]/'io.github.thierryrene.araradock.tabs.json').exists())
