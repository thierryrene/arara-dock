"""Settings of the desktop that may not exist on this system."""
from gi.repository import Gio


def stored(schema, key):
    """The settings that hold this key, or None. To open a schema that is not installed, or to
    read a key it has not got, ends the process: both are asked first."""
    source = Gio.SettingsSchemaSource.get_default()
    found = source and source.lookup(schema, True)
    return Gio.Settings.new(schema) if found and found.has_key(key) else None
