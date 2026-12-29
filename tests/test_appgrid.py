"""The chain of attempts behind the applications button. No display, no bus and no key."""
import unittest
from contextlib import redirect_stderr
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock
from gi.repository import Gio, GLib

from araradock.appgrid import (ABSENT, CLOSED, FOREIGN, GRID, INTERFACE, LATE, LOOKS, NAME, OVERVIEW,
                               PATH, REFUSED, Opener, offered, reason)

CODES = Gio.DBusError
SHOW, READ = 'ShowApplications', 'Get'


def failure(code, quark=None):
    return GLib.Error.new_literal(quark or CODES.quark(), 'ShowApplications is not allowed', int(code))


DENIED, MISSING = failure(CODES.ACCESS_DENIED), failure(CODES.UNKNOWN_METHOD)
GONE, TIMEOUT = failure(CODES.SERVICE_UNKNOWN), failure(Gio.IOErrorEnum.TIMED_OUT, Gio.io_error_quark())


class Shell:
    """A bus with a GNOME Shell on it that answers when told to."""
    def __init__(self, show=None, force=None, known=None, version='42.9', showing=False):
        self.answers = {SHOW: show, 'Set': force, 'GetAll': known}
        self.version, self.showing = version, showing
        self.opens = {SHOW}  # What opens the overview, when it is accepted.
        self.odd = {}  # Answers of a shape that is not the one GNOME Shell gives.
        self.calls, self.waiting = [], []

    def call(self, name, path, interface, method, arguments, reply, flags, timeout, cancel, then):
        assert (name, path) == (NAME, PATH) and 0 < timeout < 10000
        assert flags == Gio.DBusCallFlags.NO_AUTO_START
        self.calls.append((interface, method, arguments and arguments.unpack()))
        self.waiting.append((method, reply, then))

    def answer(self):
        method, reply, then = self.waiting.pop(0)
        problem = self.answers.get(method)
        if not problem and method in self.opens:
            self.showing = True

        def call_finish(_):
            if isinstance(problem, GLib.Error):
                raise problem
            value = GLib.Variant(*self.odd.get(method) or {
                'GetAll': ('(a{sv})', ({'ShellVersion': GLib.Variant('s', self.version),
                                       'OverviewActive': GLib.Variant('b', self.showing)},)),
                'Get': ('(v)', (GLib.Variant('b', self.showing),))}.get(method, ('()', ())))
            if not value.is_of_type(reply):  # As GDBus does.
                raise failure(Gio.IOErrorEnum.INVALID_ARGUMENT, Gio.io_error_quark())
            return value
        then(SimpleNamespace(call_finish=call_finish), None)


class Chain(unittest.TestCase):
    def opener(self, shell, sent=False):
        """sent: does the shortcut leave, and does it open the overview?"""
        self.presses, self.outcomes, self.timers = [], [], []

        def press():
            self.presses.append(len(shell.calls))
            shell.showing = shell.showing or sent == 'opens'
            return bool(sent)
        return Opener(self.outcomes.append, press, lambda then: then(shell),
                      lambda ms, run: self.timers.append(run))

    def click(self, shell, sent=False):
        opener = self.opener(shell, sent)
        opener.open()
        self.run_out(shell)
        self.assertFalse(opener.pending)
        self.assertEqual(len(self.outcomes), 1)
        return self.outcomes[0], [method for _, method, _ in shell.calls if method != 'GetAll']

    def run_out(self, shell):
        for _ in range(100):
            if shell.waiting:
                shell.answer()
            elif self.timers:
                self.assertFalse(self.timers.pop(0)())  # Never a repeating timer.
            else:
                return
        self.fail('it never ends')

    def test_accepted(self):
        shell = Shell()
        self.assertEqual(self.click(shell), (GRID, [SHOW, READ]))
        self.assertEqual(shell.calls[1], (INTERFACE, SHOW, None))  # Nothing goes with it.
        self.assertEqual(self.presses, [])

    def test_refused_then_the_shortcut(self):
        for problem in (DENIED, MISSING):
            shell = Shell(show=problem)
            self.assertEqual(self.click(shell, 'opens'), (GRID, [SHOW, READ]))
            self.assertEqual(self.presses, [2])

    def test_refused_and_no_shortcut_to_send(self):
        shell = Shell(show=DENIED)
        shell.opens.add('Set')
        self.assertEqual(self.click(shell), (OVERVIEW, [SHOW, 'Set', READ]))
        self.assertEqual(shell.calls[2][2], (INTERFACE, 'OverviewActive', True))

    def test_shortcut_that_opens_nothing(self):
        shell = Shell(show=DENIED)
        shell.opens.add('Set')
        self.assertEqual(self.click(shell, 'lost'), (OVERVIEW, [SHOW] + [READ] * LOOKS + ['Set', READ]))
        self.assertEqual(len(self.presses), 1)

    def test_everything_refused(self):
        for problem in (DENIED, MISSING):
            self.assertEqual(self.click(Shell(show=DENIED, force=problem)), (REFUSED, [SHOW, 'Set']))

    def test_accepted_but_nothing_opens(self):
        """The shell answers yes and gives up when another program holds the keyboard."""
        shell = Shell()
        shell.opens.clear()
        self.assertEqual(self.click(shell, 'opens'),
                         (CLOSED, [SHOW] + [READ] * LOOKS + ['Set'] + [READ] * LOOKS))
        self.assertEqual(self.presses, [])  # It might have been only slow, and this is a toggle.

    def test_a_late_answer_never_leads_to_the_shortcut(self):
        for problem in (TIMEOUT, failure(CODES.FAILED)):
            shell = Shell(show=problem, showing=False)
            opener = self.opener(shell, 'opens')
            opener.open()
            shell.answer()
            shell.answer()
            shell.showing = True  # It was opening all along.
            self.run_out(shell)
            self.assertEqual((self.outcomes, self.presses), ([GRID], []))

    def test_already_open_is_not_toggled(self):
        self.assertEqual(self.click(Shell(show=DENIED, showing=True), 'opens'),
                         (OVERVIEW, [SHOW, 'Set', READ]))
        self.assertEqual(self.presses, [])

    def test_nobody_or_somebody_else_answers(self):
        for known, outcome in ((GONE, ABSENT), (TIMEOUT, LATE), (MISSING, FOREIGN), (DENIED, REFUSED)):
            self.assertEqual(self.click(Shell(known=known), 'opens'), (outcome, []))
            self.assertEqual(self.presses, [])
        self.assertEqual(self.click(Shell(version=''), 'opens'), (FOREIGN, []))
        opener = Opener(self.outcomes.append, None, lambda then: then(None))
        opener.open()  # Without a session bus.
        self.assertEqual(self.outcomes[-1], ABSENT)

    def test_shell_that_ends_half_way(self):
        shell = Shell(show=GONE)
        shell.answers[READ] = GONE
        self.assertEqual(self.click(shell, 'opens'), (ABSENT, [SHOW, READ]))

    def test_answers_of_another_shape(self):
        for odd, outcome in (('GetAll', CLOSED), (READ, CLOSED), (SHOW, GRID), ('Set', CLOSED)):
            shell = Shell(show=DENIED if odd == 'Set' else None)
            shell.odd[odd] = ('(s)', ('?',)) if odd in (SHOW, 'Set') else ('()', ())
            shell.showing = odd == SHOW
            self.assertEqual(self.click(shell)[0], outcome, odd)

    def test_shortcut_that_breaks(self):
        shell = Shell(show=DENIED)
        shell.opens.add('Set')
        outcomes, trace = [], StringIO()
        opener = Opener(outcomes.append, Mock(side_effect=RuntimeError('keys')),
                        lambda then: then(shell))
        with redirect_stderr(trace):
            opener.open()
            for _ in range(4):
                shell.answer()
        self.assertEqual((outcomes, opener.pending), ([OVERVIEW], False))
        self.assertIn('RuntimeError: keys', trace.getvalue())  # Not hidden from whoever looks.

    def test_one_click_at_a_time(self):
        shell = Shell()
        opener = self.opener(shell)
        opener.open()
        opener.open()
        self.assertEqual(len(shell.calls), 1)
        self.run_out(shell)
        opener.open()
        self.assertEqual(len(shell.calls), 4)

    def test_closed_in_the_middle(self):
        for steps in range(4):
            shell = Shell(show=DENIED)
            opener = self.opener(shell, 'lost')
            opener.open()
            for _ in range(steps):
                shell.answer()
            opener.close()
            calls = len(shell.calls)
            self.run_out(shell)
            self.assertEqual((self.outcomes, len(shell.calls)), ([], calls))
            opener.open()
            self.assertEqual(len(shell.calls), calls)


class Reading(unittest.TestCase):
    def test_reasons(self):
        plain = Gio.io_error_quark()
        for error, meaning in (
                (DENIED, 'denied'), (MISSING, 'missing'), (failure(CODES.UNKNOWN_OBJECT), 'missing'),
                (failure(CODES.INVALID_ARGS), 'missing'),
                (GONE, ABSENT), (failure(CODES.NAME_HAS_NO_OWNER), ABSENT),
                (failure(CODES.NO_REPLY), ABSENT), (failure(Gio.IOErrorEnum.CLOSED, plain), ABSENT),
                (TIMEOUT, LATE), (failure(CODES.TIMED_OUT), LATE), (failure(CODES.FAILED), 'other'),
                # The same number of another kind of error means something else.
                (failure(CODES.ACCESS_DENIED, plain), 'other')):
            self.assertEqual(reason(error), meaning, error.code)

    def test_desktops(self):
        for value, expected in (('ubuntu:GNOME', True), ('GNOME', True), ('GNOME-Classic:GNOME', True),
                                ('pop:GNOME', True), ('', True), (None, True), ('KDE', False),
                                ('XFCE', False), ('X-Cinnamon', False), ('Unity:Unity7:ubuntu', False),
                                ('GNOME-Flashback:GNOME', False), ('Budgie:GNOME', False)):
            environment = {} if value is None else {'XDG_CURRENT_DESKTOP': value}
            self.assertEqual(offered(environment), expected, value)
