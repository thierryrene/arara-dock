import unittest
from unittest.mock import patch

from araradock.core import validate
from araradock.history import History, LIMIT, MAX_BYTES, SECRET, shorten, wanted


class Model(unittest.TestCase):
    def test_newest_first_up_to_the_limit(self):
        history = History()
        for i in range(LIMIT + 5):
            self.assertTrue(history.add(str(i)))
        self.assertEqual(history.entries, [str(i) for i in range(LIMIT + 4, 4, -1)])

    def test_duplicates_move_to_the_top(self):
        history = History()
        for text in ('a', 'b', 'c', 'a'):
            history.add(text)
        self.assertEqual(history.entries, ['a', 'c', 'b'])
        self.assertFalse(history.add('a'))

    def test_empty_and_oversized_are_skipped(self):
        history = History(max_bytes=8)
        for text in (None, '', '  \n\t', 'x' * 9, 'é' * 5):
            self.assertFalse(history.add(text))
        self.assertTrue(history.add('é' * 4))
        self.assertEqual(history.entries, ['é' * 4])

    def test_clear(self):
        history = History()
        history.add('a')
        history.clear()
        self.assertEqual(history.entries, [])

    def test_a_refused_secret_stays_out_even_without_its_mark(self):
        history = History()
        history.add('antes')
        history.add('senha')
        self.assertTrue(history.refuse('senha'))
        self.assertFalse(history.add('senha'))
        self.assertEqual(history.entries, ['antes'])
        history.clear()
        self.assertFalse(history.add('senha'))
        self.assertNotIn(b'senha', b''.join(history.refused))
        self.assertFalse(history.refuse(None))
        with patch.object(history, 'digest') as digest:  # Never kept, so not worth hashing.
            self.assertFalse(history.refuse('x' * (MAX_BYTES + 1)))
        digest.assert_not_called()

    def test_only_unmarked_plain_text_is_wanted(self):
        text = ['TARGETS', 'UTF8_STRING', 'text/plain']
        self.assertTrue(wanted(text))
        self.assertTrue(wanted(['text/html', 'text/plain;charset=utf-8']))
        for extra in (SECRET, 'text/uri-list', 'x-special/gnome-copied-files', 'image/png'):
            with self.subTest(extra=extra):
                self.assertFalse(wanted(text + [extra]))
        self.assertFalse(wanted(['TARGETS', 'text/html']))
        self.assertFalse(wanted([]))

    def test_rows_are_one_short_line(self):
        self.assertEqual(shorten('  uma\n\tlinha  '), 'uma linha')
        long = shorten('palavra ' * 100)
        self.assertEqual((len(long), long[-1]), (64, '…'))
        self.assertEqual(shorten('a' + ' ' * 500 + 'b'), 'a…')

    def test_preference_is_off_by_default(self):
        self.assertFalse(validate({})['clipboard'])
        with self.assertRaises(ValueError):
            validate({'clipboard': 'sim'})
