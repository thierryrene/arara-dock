import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from araradock.core import DEFAULTS, load, save, validate
from araradock.registry import KEYS, WIDGETS, arrange


class Registry(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual({s.key for s in WIDGETS if s.default},
                         {'appgrid', 'stacks', 'media', 'metrics', 'network', 'trash'})
        self.assertEqual(DEFAULTS['widget_order'], list(KEYS))
        self.assertTrue(all(DEFAULTS[s.key] is s.default for s in WIDGETS))

    def test_order_is_kept_and_completed(self):
        self.assertEqual(arrange(()), list(KEYS))
        reverse = list(KEYS[::-1])
        self.assertEqual(arrange(reverse), reverse)
        self.assertEqual(arrange(['trash', 'gone', 'trash', 'media'])[:5],
                         ['appgrid', 'stacks', 'trash', 'power', 'media'])
        # A widget that did not exist yet goes after its default neighbour.
        order = arrange([key for key in reverse if key != 'network'])
        self.assertEqual(order[order.index('metrics') + 1], 'network')
        self.assertEqual(arrange(['metrics'])[:3], ['appgrid', 'stacks', 'media'])
        self.assertEqual(sorted(order), sorted(KEYS))

    def test_old_settings(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            path.write_text(json.dumps({'media': False, 'metrics': True, 'network': False}))
            issues = []
            prefs = load(path, issues)
            self.assertEqual((prefs['media'], prefs['metrics'], prefs['network'], prefs['trash'],
                              prefs['clock']), (False, True, False, True, False))
            self.assertEqual((prefs['widget_order'], issues), (list(KEYS), []))
            self.assertEqual((prefs['appgrid'], prefs['appgrid_place']), (True, 'start'))
            save(path, dict(prefs, widget_order=list(KEYS[::-1]), clock=True))
            self.assertEqual(load(path)['widget_order'], list(KEYS[::-1]))

    def test_damaged_order(self):
        for bad in ('trash', [1], {}):
            with self.assertRaises(ValueError):
                validate({'widget_order': bad})
        with self.assertRaises(ValueError):
            validate({'appgrid_place': 'end'})
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            path.write_text(json.dumps({'widget_order': 7, 'clock': True}))
            prefs = load(path)
            self.assertEqual((prefs['widget_order'], prefs['clock']), (list(KEYS), True))
