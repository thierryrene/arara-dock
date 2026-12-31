"""Decisions of the session tiles, without a display and with buses that only take notes."""
import unittest
from unittest.mock import Mock, patch

from gi.repository import Gio, GLib

from araradock.gsettings import stored
from araradock.session import ORDERS, PATIENCE, UNHURRIED, Session

SCREEN = 'org.gnome.ScreenSaver'
MANAGER = 'org.gnome.SessionManager'
LOGIN = 'org.freedesktop.login1'


class Bus:
    """answers maps a method, or a name asked about, to a value or to the name of an error."""
    def __init__(self, **answers):
        self.answers, self.calls = answers, []

    def call(self, name, path, interface, method, arguments, reply, flags, patience, cancel, then):
        unpacked = arguments and arguments.unpack()
        signature = arguments and arguments.get_type_string()
        self.calls.append((name, path, interface, method, signature, unpacked, flags, patience))
        key = unpacked[0].rsplit('.', 1)[1] if method == 'NameHasOwner' else method
        then(self, self.answers.get(key, ()))

    def call_finish(self, answer):
        if isinstance(answer, str):
            raise Gio.DBusError.new_for_dbus_error(answer, 'no')
        return GLib.Variant('()', ()) if answer == () else answer


def session(session_bus, system_bus):
    return Session(lambda done: done(session_bus), lambda done: done(system_bus))


def text(value):
    return GLib.Variant('(s)', (value,))


def flag(value):
    return GLib.Variant('(b)', (value,))


def asked(session_bus, system_bus):
    answers = {}
    session(session_bus, system_bus).ask(answers.__setitem__)
    return answers


class Orders(unittest.TestCase):
    def test_each_action_sends_exactly_its_call(self):
        sent = {
            'lock': (SCREEN, '/org/gnome/ScreenSaver', SCREEN, 'Lock', None, None),
            'suspend': (LOGIN, '/org/freedesktop/login1', LOGIN + '.Manager', 'Suspend',
                        '(b)', (True,)),
            'logout': (MANAGER, '/org/gnome/SessionManager', MANAGER, 'Logout', '(u)', (0,)),
            'reboot': (MANAGER, '/org/gnome/SessionManager', MANAGER, 'Reboot', None, None),
            'shutdown': (MANAGER, '/org/gnome/SessionManager', MANAGER, 'Shutdown', None, None),
        }
        self.assertEqual(set(sent), set(ORDERS))
        for action, expected in sent.items():
            with self.subTest(action):
                buses, taken = (Bus(), Bus()), []
                session(*buses).run(action, taken.append)
                used, other = buses[::-1] if action == 'suspend' else buses
                self.assertEqual(used.calls, [(*expected, Gio.DBusCallFlags.NO_AUTO_START,
                                               UNHURRIED.get(action, PATIENCE))])
                self.assertEqual((other.calls, taken), ([], [True]))

    def test_an_answer_that_waits_for_the_user_has_no_limit(self):
        self.assertEqual({action for action in ORDERS if UNHURRIED.get(action) == GLib.MAXINT},
                         {'logout', 'reboot', 'shutdown'})

    def test_a_refusal_and_a_missing_bus_are_told(self):
        taken = []
        session(Bus(Reboot='org.freedesktop.DBus.Error.AccessDenied'), Bus()).run('reboot',
                                                                                  taken.append)
        session(Bus(), None).run('suspend', taken.append)
        self.assertEqual(taken, [False, False])


class Offers(unittest.TestCase):
    def everything(self, **changes):
        return Bus(**{'ScreenSaver': flag(True), 'SessionManager': flag(True),
                      'CanShutdown': flag(True), **changes})

    def test_everything_there_and_only_questions_are_sent(self):
        buses = self.everything(), Bus(CanSuspend=text('yes'))
        self.assertEqual(set(asked(*buses).values()), {True})
        self.assertEqual({call[3] for bus in buses for call in bus.calls},
                         {'NameHasOwner', 'CanShutdown', 'CanSuspend'})

    def test_suspend_answers(self):
        for answer, usable in (('yes', True), ('challenge', True), ('no', False), ('na', False)):
            with self.subTest(answer):
                offers = asked(self.everything(), Bus(CanSuspend=text(answer)))
                self.assertIs(offers['suspend'], usable)

    def test_missing_services(self):
        offers = asked(Bus(ScreenSaver=flag(False), SessionManager=flag(False)),
                       Bus(CanSuspend='org.freedesktop.DBus.Error.ServiceUnknown'))
        self.assertEqual(offers, dict.fromkeys(ORDERS))
        self.assertEqual(asked(None, None), dict.fromkeys(ORDERS))

    def test_a_service_that_says_no_or_does_not_know_the_question(self):
        offers = asked(self.everything(CanShutdown=flag(False)),
                       Bus(CanSuspend='org.freedesktop.DBus.Error.AccessDenied'))
        self.assertEqual((offers['suspend'], offers['logout'], offers['reboot'],
                          offers['shutdown']), (False, True, False, False))
        offers = asked(self.everything(CanShutdown='org.freedesktop.DBus.Error.UnknownMethod'),
                       Bus(CanSuspend=text('yes')))
        self.assertEqual((offers['reboot'], offers['shutdown']), (True, True))


class Stored(unittest.TestCase):
    def test_no_schema_or_no_key_means_no_settings(self):
        with patch.object(Gio.SettingsSchemaSource, 'get_default') as source:
            source.return_value.lookup.return_value = None
            self.assertIsNone(stored('org.example', 'key'))
            source.return_value.lookup.return_value = Mock(**{'has_key.return_value': False})
            self.assertIsNone(stored('org.example', 'key'))
            source.return_value = None
            self.assertIsNone(stored('org.example', 'key'))


if __name__ == '__main__':
    unittest.main()
