"""A stand-in for GNOME Shell on the private bus of the tests. Never the real one."""
import os
from gi.repository import Gio, GLib

assert os.environ.get('ARARA_ISOLATED') == 'yes'
XML = """<node><interface name="org.gnome.Shell">
<method name="ShowApplications"/><method name="FocusSearch"/>
<method name="Eval"><arg type="s" direction="in"/><arg type="b" direction="out"/>
<arg type="s" direction="out"/></method>
<property name="ShellVersion" type="s" access="read"/>
<property name="OverviewActive" type="b" access="%s"/>
</interface></node>"""

ODD = """<node><interface name="org.freedesktop.DBus.Properties"><method name="GetAll">
<arg type="s" direction="in"/></method></interface></node>"""


class Shell:
    """grid: does it take ShowApplications? overview: may anyone set OverviewActive?
    odd: does it answer in a shape of its own when asked for its properties?

    On a connection of its own, as a real one: the dock would otherwise be talking to itself.
    """
    def __init__(self, grid=True, overview=True, version='42.9', deaf=False, odd=False):
        self.grid, self.version, self.deaf = grid, version, deaf
        self.calls, self.showing = [], False
        self.bus = Gio.DBusConnection.new_for_address_sync(
            os.environ['DBUS_SESSION_BUS_ADDRESS'],
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        info = Gio.DBusNodeInfo.new_for_xml(XML % ('readwrite' if overview else 'read'))
        self.bus.register_object('/org/gnome/Shell', info.interfaces[0], self.called, self.read,
                                 self.written)
        if odd:
            info = Gio.DBusNodeInfo.new_for_xml(ODD)
            self.bus.register_object('/org/gnome/Shell', info.interfaces[0], lambda *call: (
                self.calls.append((call[4], ())), call[-1].return_value(None)), None, None)
        self.owner = Gio.bus_own_name_on_connection(self.bus, 'org.gnome.Shell',
                                                    Gio.BusNameOwnerFlags.NONE, None, None)

    def called(self, bus, sender, path, interface, method, arguments, invocation):
        self.calls.append((method, arguments.unpack()))
        if self.deaf:
            return
        if self.grid and method == 'ShowApplications':
            self.showing = True
            invocation.return_value(None)
        else:
            invocation.return_dbus_error('org.freedesktop.DBus.Error.AccessDenied',
                                         method + ' is not allowed')

    def read(self, bus, sender, path, interface, name):
        self.calls.append(('read', name))
        shown = self.showing() if callable(self.showing) else self.showing
        return GLib.Variant('s', self.version) if name == 'ShellVersion' else GLib.Variant('b', shown)

    def written(self, bus, sender, path, interface, name, value):
        self.calls.append((name, value.unpack()))
        self.showing = value.unpack()
        return True

    def asked(self):
        """What was asked of it, besides reading what it shows."""
        return [call for call in self.calls if call[0] != 'read']

    def close(self):
        Gio.bus_unown_name(self.owner)
        self.bus.close_sync(None)
