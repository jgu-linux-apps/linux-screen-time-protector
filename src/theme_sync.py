"""Follows the Aurora theme and the language chosen in the parent panel or in
the app's Settings.

The only stored theme preference is the GSettings key "theme" of the GNOME
Shell extension's schema (org.gnome.shell.extensions.linux-screen-time-protector).
The app reads that same key (no second setting) and applies Aurora Light or
Aurora Dark at once when the parent panel switches it. If the schema cannot be
found, the app keeps its default look.
"""

from pathlib import Path

import gi

gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib  # noqa: E402

import i18n  # noqa: E402

SCHEMA_ID = "org.gnome.shell.extensions.linux-screen-time-protector"
EXTENSION_UUID = "linux-screen-time-protector@jgu"

SCHEMES = {
    "light": Adw.ColorScheme.FORCE_LIGHT,
    "dark": Adw.ColorScheme.FORCE_DARK,
}


def _schema_dirs():
    data_home = Path(GLib.get_user_data_dir())
    yield data_home / "gnome-shell" / "extensions" / EXTENSION_UUID / "schemas"

    for data_dir in GLib.get_system_data_dirs():
        yield Path(data_dir) / "gnome-shell" / "extensions" / EXTENSION_UUID / "schemas"

    # Running from the source tree before the extension is installed.
    yield Path(__file__).resolve().parent.parent / "gnome-extension" / "schemas"


def _load_settings():
    default_source = Gio.SettingsSchemaSource.get_default()

    for directory in _schema_dirs():
        if not (directory / "gschemas.compiled").is_file():
            continue

        try:
            source = Gio.SettingsSchemaSource.new_from_directory(
                str(directory), default_source, False
            )
        except GLib.Error:
            continue

        schema = source.lookup(SCHEMA_ID, False)
        if schema is not None and schema.has_key("theme"):
            return Gio.Settings.new_full(schema, None, None)

    return None


class ThemeSync:
    def __init__(self, on_language_changed=None):
        self.settings = _load_settings()
        self._on_language_changed = on_language_changed

        if self.settings is None:
            i18n.set_language("system")
            return

        self.settings.connect("changed::theme", self._apply)
        self._apply()

        if self.settings.props.settings_schema.has_key("language"):
            i18n.set_language(self.settings.get_string("language"))
            self.settings.connect("changed::language", self._language_changed)
        else:
            i18n.set_language("system")

    def _language_changed(self, *args):
        before = i18n.language()
        after = i18n.set_language(self.settings.get_string("language"))
        if after != before and self._on_language_changed:
            self._on_language_changed()

    def _apply(self, *args):
        theme = self.settings.get_string("theme")
        Adw.StyleManager.get_default().set_color_scheme(
            SCHEMES.get(theme, Adw.ColorScheme.FORCE_LIGHT)
        )
