
#!/usr/bin/env python3

import gi
import time
import secrets
import json

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, Gio, GLib
from pin_manager import PinManager
from i18n import _, error_text, retranslate
from i18n import language as i18n_language  # noqa: F401  (tests)
from theme_sync import ThemeSync


APP_ID = "pl.jgu.LinuxScreenTimeProtector"

SHELL_BUS = "org.gnome.Shell"
SHELL_PATH = "/org/gnome/Shell/Extensions/LinuxScreenTimeProtector"
SHELL_INTERFACE = (
    "org.gnome.Shell.Extensions.LinuxScreenTimeProtector"
)


class ScreenTimeProtector(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)

        self.pin_manager = PinManager()
        self.pin_dialog = None
        self.pin_status_label = None
        self.pin_button = None

        self.timer_id = None
        self.deadline = None
        self.total_seconds = 0
        self.remaining_seconds = 0

        self.window_records = []
        self.window_refresh_id = None
        self.session_bus = None
        self.lock_token = None
        self.window_lock_timer_id = None
        self.locked_window_label = None

        # Read by the panel icon of the GNOME Shell extension (org.gtk.Actions):
        # "status" carries the countdown state, "quit" closes the app.
        self.status_action = Gio.SimpleAction.new_stateful(
            "status",
            None,
            GLib.Variant("s", "{}"),
        )
        self.status_action.set_enabled(False)
        self.add_action(self.status_action)

        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", self.on_quit_action)
        self.add_action(quit_action)

        self.connect(
            "shutdown",
            self.on_application_shutdown,
        )

    def do_activate(self):
        if hasattr(self, "window"):
            self.window.present()
            return

        self.theme_sync = ThemeSync(on_language_changed=self.rebuild_ui)
        self.build_ui()
        self.window.present()
        GLib.idle_add(self.ensure_pin_configured)

        self.refresh_windows()
        self.window_refresh_id = GLib.timeout_add_seconds(
            5,
            self.refresh_windows
        )

    def build_ui(self):
        self.window = Adw.ApplicationWindow(
            application=self,
            title="Linux Screen Time Protector",
            default_width=560,
            default_height=820,
        )

        self.window.connect("close-request", self.on_close_request)

        settings_action = Gio.SimpleAction.new("settings", None)
        settings_action.connect("activate", self.on_settings_action)
        self.add_action(settings_action)

        self.build_content()
        self.load_css()

    def build_content(self):
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()

        menu = Gio.Menu()
        menu.append(_("Ustawienia"), "app.settings")
        menu_button = Gtk.MenuButton(
            icon_name="open-menu-symbolic",
            menu_model=menu,
            tooltip_text=_("Menu główne"),
        )
        header.pack_end(menu_button)
        toolbar.add_top_bar(header)

        root = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=18,
        )
        root.set_margin_top(18)
        root.set_margin_bottom(24)
        root.set_margin_start(24)
        root.set_margin_end(24)

        clamp = Adw.Clamp(maximum_size=520)
        clamp.set_child(root)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC,
        )
        scrolled.set_child(clamp)

        toolbar.set_content(scrolled)
        self.window.set_content(toolbar)

        # Nagłówek
        heading = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=5,
        )
        heading.set_margin_bottom(4)

        title = Gtk.Label(label=_("Czas przed ekranem"))
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)

        subtitle = Gtk.Label(
            label=_("Prosta kontrola czasu korzystania z komputera")
        )
        subtitle.add_css_class("dim-label")
        subtitle.set_halign(Gtk.Align.START)
        subtitle.set_wrap(True)

        heading.append(title)
        heading.append(subtitle)
        root.append(heading)

        # Karta timera
        timer_card = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=16,
        )
        timer_card.add_css_class("card")

        timer_content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
        )
        timer_content.set_margin_top(22)
        timer_content.set_margin_bottom(22)
        timer_content.set_margin_start(20)
        timer_content.set_margin_end(20)

        timer_caption = Gtk.Label(label=_("POZOSTAŁY CZAS"))
        timer_caption.add_css_class("caption")
        timer_caption.add_css_class("dim-label")

        self.timer_label = Gtk.Label(label="30:00")
        self.timer_label.add_css_class("timer-display")

        self.progress = Gtk.ProgressBar()
        self.progress.set_fraction(0)
        self.progress.set_show_text(False)

        self.status_label = Gtk.Label(
            label=_("Wybierz czas i rozpocznij odliczanie")
        )
        self.status_label.add_css_class("dim-label")
        self.status_label.set_wrap(True)
        self.status_label.set_justify(Gtk.Justification.CENTER)

        timer_content.append(timer_caption)
        timer_content.append(self.timer_label)
        timer_content.append(self.progress)
        timer_content.append(self.status_label)
        timer_card.append(timer_content)
        root.append(timer_card)

        # Wybór czasu
        duration_title = Gtk.Label(label=_("Ustaw czas"))
        duration_title.add_css_class("title-3")
        duration_title.set_halign(Gtk.Align.START)
        root.append(duration_title)

        presets = Gtk.FlowBox()
        presets.set_selection_mode(Gtk.SelectionMode.NONE)
        presets.set_homogeneous(True)
        presets.set_column_spacing(8)
        presets.set_row_spacing(8)
        presets.set_max_children_per_line(5)
        presets.set_min_children_per_line(3)

        for minutes in (10, 15, 30, 45, 60):
            button = Gtk.Button(label=_("{minutes} min", minutes=minutes))
            button.add_css_class("pill")
            button.connect(
                "clicked",
                self.on_preset_clicked,
                minutes,
            )
            presets.append(button)

        root.append(presets)

        custom_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=12,
        )

        custom_label = Gtk.Label(label=_("Własny czas (minuty)"))
        custom_label.set_halign(Gtk.Align.START)
        custom_label.set_hexpand(True)

        self.custom_time = Gtk.SpinButton.new_with_range(
            1, 240, 1
        )
        self.custom_time.set_value(30)
        self.custom_time.set_numeric(True)
        self.custom_time.set_width_chars(5)

        custom_row.append(custom_label)
        custom_row.append(self.custom_time)
        root.append(custom_row)

        # Sterowanie timerem
        controls = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10,
        )
        controls.set_homogeneous(True)

        self.start_button = Gtk.Button(label=_("Rozpocznij"))
        self.start_button.add_css_class("suggested-action")
        self.start_button.add_css_class("pill")
        self.start_button.connect(
            "clicked",
            self.on_start_clicked,
        )

        self.stop_button = Gtk.Button(label=_("Zatrzymaj"))
        self.stop_button.add_css_class("pill")
        self.stop_button.set_sensitive(False)
        self.stop_button.connect(
            "clicked",
            self.on_stop_clicked,
        )

        controls.append(self.start_button)
        controls.append(self.stop_button)
        root.append(controls)

        # Blokada wybranego okna
        window_card = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
        )
        window_card.add_css_class("card")

        window_content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
        )
        window_content.set_margin_top(18)
        window_content.set_margin_bottom(18)
        window_content.set_margin_start(18)
        window_content.set_margin_end(18)

        window_title = Gtk.Label(label=_("Blokada aplikacji"))
        window_title.add_css_class("title-3")
        window_title.set_halign(Gtk.Align.START)

        window_description = Gtk.Label(
            label=_(
                "Wybierz otwarte okno aplikacji, które chcesz objąć blokadą."
            )
        )
        window_description.add_css_class("dim-label")
        window_description.set_wrap(True)
        window_description.set_halign(Gtk.Align.START)
        window_description.set_xalign(0)

        select_label = Gtk.Label(label=_("Dostępne okna"))
        select_label.set_halign(Gtk.Align.START)

        self.window_model = Gtk.StringList.new(
            [_("Ładowanie listy okien...")]
        )

        self.window_dropdown = Gtk.DropDown.new(
            self.window_model,
            None,
        )
        self.window_dropdown.set_hexpand(True)
        self.window_dropdown.set_sensitive(False)
        self.window_dropdown.connect(
            "notify::selected",
            self.on_window_selection_changed,
        )

        selection_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8,
        )

        selection_row.append(self.window_dropdown)

        self.refresh_button = Gtk.Button(
            icon_name="view-refresh-symbolic"
        )
        self.refresh_button.set_tooltip_text(
            _("Odśwież listę okien")
        )
        self.refresh_button.connect(
            "clicked",
            self.on_refresh_clicked,
        )

        selection_row.append(self.refresh_button)

        self.window_details = Gtk.Label(
            label=_("Nie wybrano okna")
        )
        self.window_details.add_css_class("dim-label")
        self.window_details.set_wrap(True)
        self.window_details.set_halign(Gtk.Align.START)
        self.window_details.set_xalign(0)

        self.window_status = Gtk.Label(
            label=_("Oczekiwanie na połączenie z GNOME")
        )
        self.window_status.add_css_class("caption")
        self.window_status.add_css_class("dim-label")
        self.window_status.set_wrap(True)
        self.window_status.set_halign(Gtk.Align.START)
        self.window_status.set_xalign(0)

        window_content.append(window_title)
        window_content.append(window_description)
        window_content.append(select_label)
        window_content.append(selection_row)
        self.lock_during_countdown = Gtk.CheckButton(
            label=_("Zablokuj wybrane okno na czas odliczania")
        )
        self.lock_during_countdown.set_active(True)

        window_content.append(self.lock_during_countdown)
        window_content.append(self.window_details)
        window_content.append(self.window_status)

        self.test_lock_button = Gtk.Button(
            label=_("Zablokuj wybrane okno (test 15 s)")
        )
        self.test_lock_button.add_css_class("suggested-action")
        self.test_lock_button.add_css_class("pill")
        self.test_lock_button.connect(
            "clicked",
            self.on_test_window_lock_clicked,
        )
        window_content.append(self.test_lock_button)

        window_card.append(window_content)
        root.append(window_card)

        # Blokada ekranu
        lock_card = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
        )
        lock_card.add_css_class("card")

        lock_content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8,
        )
        lock_content.set_margin_top(16)
        lock_content.set_margin_bottom(16)
        lock_content.set_margin_start(16)
        lock_content.set_margin_end(16)

        lock_title = Gtk.Label(label=_("Blokada ekranu"))
        lock_title.add_css_class("title-3")
        lock_title.set_halign(Gtk.Align.START)

        lock_description = Gtk.Label(
            label=_(
                "Możesz w dowolnym momencie zablokować ekran "
                "za pomocą systemowego mechanizmu GNOME."
            )
        )
        lock_description.add_css_class("dim-label")
        lock_description.set_wrap(True)
        lock_description.set_halign(Gtk.Align.START)
        lock_description.set_xalign(0)

        self.lock_button = Gtk.Button(
            label=_("Zablokuj ekran teraz")
        )
        self.lock_button.add_css_class("pill")
        self.lock_button.connect(
            "clicked",
            self.on_lock_clicked,
        )

        lock_content.append(lock_title)
        lock_content.append(lock_description)
        lock_content.append(self.lock_button)
        lock_card.append(lock_content)
        root.append(lock_card)

        self.build_pin_card(root)

    def rebuild_ui(self):
        """Builds the window content again in the new language, keeping state."""
        if not hasattr(self, "window"):
            return

        minutes = self.custom_time.get_value_as_int()
        lock_during = self.lock_during_countdown.get_active()
        status = self.status_label.get_text()
        settings_dialog = getattr(self, "settings_dialog", None)

        self.build_content()

        self.custom_time.set_value(minutes)
        self.lock_during_countdown.set_active(lock_during)
        running = self.deadline is not None
        self.start_button.set_sensitive(not running)
        self.custom_time.set_sensitive(not running)
        self.stop_button.set_sensitive(running)
        if running:
            self.status_label.set_text(_("Odliczanie trwa"))
            self.update_timer()
        elif status:
            self.status_label.set_text(retranslate(status))
        self.update_pin_card()
        self.refresh_windows()
        if self.locked_window_label:
            self.window_status.set_text(_(
                "Okno zablokowane do końca odliczania: {window}",
                window=self.locked_window_label,
            ))

        if settings_dialog is not None:
            settings_dialog.close()
            self.show_settings()

    # ---------------------------------------------------------
    # Settings
    # ---------------------------------------------------------

    def on_settings_action(self, action, parameter):
        self.show_settings()

    def show_settings(self):
        settings = self.theme_sync.settings
        dialog = Adw.PreferencesDialog(title=_("Ustawienia"))
        page = Adw.PreferencesPage(
            title=_("Ustawienia"),
            icon_name="preferences-system-symbolic",
        )
        dialog.add(page)

        group = Adw.PreferencesGroup(title=_("Wygląd"))
        page.add(group)

        if settings is None:
            group.set_description(
                _("Ustawienia są niedostępne: brak rozszerzenia GNOME.")
            )

        language_values = ["system", "pl", "en"]
        language_row = Adw.ComboRow(
            title=_("Język"),
            subtitle=_("Język aplikacji i panelu rodzica"),
            model=Gtk.StringList.new([_("Systemowy"), "Polski", "English"]),
        )
        theme_values = ["light", "dark"]
        theme_row = Adw.ComboRow(
            title=_("Motyw"),
            subtitle=_("Aurora Light i Aurora Dark, wspólne z panelem rodzica"),
            model=Gtk.StringList.new(["Aurora Light", "Aurora Dark"]),
        )
        group.add(language_row)
        group.add(theme_row)

        if settings is None:
            language_row.set_sensitive(False)
            theme_row.set_sensitive(False)
        else:
            def select(row, values, key):
                value = settings.get_string(key)
                row.set_selected(values.index(value) if value in values else 0)

            # An older schema copy without "language": only the theme changes.
            has_language = settings.props.settings_schema.has_key("language")
            language_row.set_sensitive(has_language)
            if has_language:
                select(language_row, language_values, "language")
            select(theme_row, theme_values, "theme")

            def on_selected(row, param, values, key):
                value = values[row.get_selected()]
                if settings.get_string(key) != value:
                    settings.set_string(key, value)

            if has_language:
                language_row.connect(
                    "notify::selected", on_selected, language_values, "language")
            theme_row.connect(
                "notify::selected", on_selected, theme_values, "theme")

        def on_closed(*args):
            if getattr(self, "settings_dialog", None) is dialog:
                self.settings_dialog = None

        dialog.connect("closed", on_closed)
        self.settings_dialog = dialog
        self.settings_rows = (language_row, theme_row)
        dialog.present(self.window)


    # ---------------------------------------------------------
    # PIN rodzica
    # ---------------------------------------------------------

    def build_pin_card(self, root):
        card = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8
        )
        card.add_css_class("card")
        card.set_margin_start(18)
        card.set_margin_end(18)
        card.set_margin_top(8)
        card.set_margin_bottom(18)
        card.set_hexpand(True)

        title = Gtk.Label(label=_("PIN rodzica"))
        title.set_xalign(0)
        title.add_css_class("heading")
        card.append(title)

        self.pin_status_label = Gtk.Label()
        self.pin_status_label.set_xalign(0)
        self.pin_status_label.set_wrap(True)
        card.append(self.pin_status_label)

        self.pin_button = Gtk.Button()
        self.pin_button.set_halign(Gtk.Align.START)
        self.pin_button.connect("clicked", self.on_pin_button_clicked)
        card.append(self.pin_button)

        root.append(card)
        self.update_pin_card()

    def update_pin_card(self):
        if self.pin_status_label is None or self.pin_button is None:
            return

        try:
            configured = self.pin_manager.is_configured()
        except Exception as error:
            self.pin_status_label.set_text(
                _("Błąd konfiguracji PIN-u: {error}", error=error_text(error))
            )
            self.pin_button.set_label(_("Konfiguracja niedostępna"))
            self.pin_button.set_sensitive(False)
            return

        if configured:
            self.pin_status_label.set_text(
                _("PIN rodzica jest skonfigurowany.")
            )
            self.pin_button.set_label(_("Zmień PIN"))
        else:
            self.pin_status_label.set_text(
                _("Ustaw PIN, aby zabezpieczyć panel rodzica.")
            )
            self.pin_button.set_label(_("Ustaw PIN rodzica"))

    def ensure_pin_configured(self):
        try:
            configured = self.pin_manager.is_configured()
        except Exception as error:
            self.show_pin_configuration_error(str(error))
            return GLib.SOURCE_REMOVE

        if not configured:
            self.show_pin_dialog(first_setup=True)

        return GLib.SOURCE_REMOVE

    def on_pin_button_clicked(self, button):
        try:
            configured = self.pin_manager.is_configured()
        except Exception as error:
            self.show_pin_configuration_error(str(error))
            return

        self.show_pin_dialog(first_setup=not configured)

    def show_pin_configuration_error(self, message):
        dialog = Gtk.Window(
            title=_("Błąd konfiguracji PIN-u"),
            transient_for=self.window,
            modal=True,
            default_width=420,
            resizable=False
        )

        content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )
        content.set_margin_top(20)
        content.set_margin_bottom(20)
        content.set_margin_start(20)
        content.set_margin_end(20)

        label = Gtk.Label(
            label=_(
                "Nie można bezpiecznie odczytać konfiguracji PIN-u.\n\n"
                "{message}\n\n"
                "Aplikacja zostanie zamknięta.",
                message=error_text(message),
            )
        )
        label.set_wrap(True)
        content.append(label)

        button = Gtk.Button(label=_("Zamknij aplikację"))
        button.connect("clicked", lambda *_: self.quit())
        content.append(button)

        dialog.set_child(content)
        dialog.present()

    def show_pin_dialog(self, first_setup=False):
        if self.pin_dialog is not None:
            self.pin_dialog.present()
            return

        dialog = Gtk.Window(
            title=_("Ustaw PIN rodzica") if first_setup else _("Zmień PIN rodzica"),
            transient_for=self.window,
            modal=True,
            default_width=390,
            resizable=False
        )

        content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )
        content.set_margin_top(20)
        content.set_margin_bottom(20)
        content.set_margin_start(20)
        content.set_margin_end(20)

        heading = Gtk.Label(
            label=(
                _("Ustaw sześciocyfrowy PIN rodzica.")
                if first_setup
                else _("Podaj aktualny PIN i ustaw nowy.")
            )
        )
        heading.set_xalign(0)
        heading.set_wrap(True)
        content.append(heading)

        entries = {}

        def add_password_entry(key, placeholder):
            entry = Gtk.Entry()
            entry.set_visibility(False)
            entry.set_input_purpose(Gtk.InputPurpose.DIGITS)
            entry.set_placeholder_text(placeholder)
            entry.set_hexpand(True)
            content.append(entry)
            entries[key] = entry
            return entry

        if not first_setup:
            add_password_entry("current", _("Aktualny PIN"))

        new_entry = add_password_entry("new", _("Nowy PIN — 6 cyfr"))
        add_password_entry("confirmation", _("Powtórz nowy PIN"))

        status = Gtk.Label(label="")
        status.set_xalign(0)
        status.set_wrap(True)
        status.add_css_class("error")
        content.append(status)

        buttons = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=8
        )
        buttons.set_halign(Gtk.Align.END)

        cancel = Gtk.Button(label=_("Anuluj"))
        save = Gtk.Button(label=_("Zapisz PIN"))
        save.add_css_class("suggested-action")

        buttons.append(cancel)
        buttons.append(save)
        content.append(buttons)

        self.pin_dialog = dialog

        def close_dialog(*_):
            if self.pin_dialog is dialog:
                self.pin_dialog = None
            dialog.close()

        def on_close_request(*_):
            if self.pin_dialog is dialog:
                self.pin_dialog = None

            if first_setup:
                try:
                    if not self.pin_manager.is_configured():
                        self.quit()
                except Exception:
                    self.quit()

            return False

        def save_pin(*_):
            new_pin = new_entry.get_text()
            confirmation = entries["confirmation"].get_text()

            try:
                if first_setup:
                    self.pin_manager.set_pin(new_pin, confirmation)
                else:
                    current_pin = entries["current"].get_text()
                    self.pin_manager.change_pin(
                        current_pin,
                        new_pin,
                        confirmation
                    )

            except Exception as error:
                status.set_text(error_text(error))
                return

            self.update_pin_card()
            close_dialog()

        cancel.connect("clicked", close_dialog)
        save.connect("clicked", save_pin)
        dialog.connect("close-request", on_close_request)

        dialog.set_child(content)
        dialog.set_default_widget(save)
        dialog.present()
        new_entry.grab_focus()

    def load_css(self):
        css = """
        .timer-display {
            font-size: 58px;
            font-weight: 700;
            font-variant-numeric: tabular-nums;
            margin-top: 4px;
            margin-bottom: 4px;
        }

        .card {
            border-radius: 16px;
            background-color: alpha(currentColor, 0.045);
        }

        progressbar trough {
            min-height: 8px;
            border-radius: 8px;
        }

        progressbar progress {
            border-radius: 8px;
        }
        """

        provider = Gtk.CssProvider()
        provider.load_from_data(css.encode("utf-8"))

        Gtk.StyleContext.add_provider_for_display(
            self.window.get_display(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    # ---------------------------------------------------------
    # GNOME Shell / D-Bus
    # ---------------------------------------------------------

    def call_shell_extension(self, method):
        if self.session_bus is None:
            self.session_bus = Gio.bus_get_sync(
                Gio.BusType.SESSION,
                None,
            )

        reply = self.session_bus.call_sync(
            SHELL_BUS,
            SHELL_PATH,
            SHELL_INTERFACE,
            method,
            None,
            GLib.VariantType.new("(s)"),
            Gio.DBusCallFlags.NONE,
            3000,
            None,
        )

        return reply.unpack()[0]

    def refresh_windows(self, *args):
        try:
            raw_data = self.call_shell_extension("ListWindows")
            records = json.loads(raw_data)

            if not isinstance(records, list):
                raise ValueError(
                    _("Nieprawidłowy format listy okien")
                )

            self.update_window_list(records)

            count = len(records)
            self.window_status.set_text(
                _("Połączono z GNOME • Dostępne okna: {count}", count=count)
            )

        except Exception as error:
            self.window_records = []
            self.window_model = Gtk.StringList.new(
                [_("Brak połączenia z rozszerzeniem GNOME")]
            )
            self.window_dropdown.set_model(self.window_model)
            self.window_dropdown.set_selected(0)
            self.window_dropdown.set_sensitive(False)
            self.window_details.set_text(
                _("Lista okien jest niedostępna.")
            )
            self.window_status.set_text(
                _("Nie można pobrać okien: {error}", error=error)
            )

        return GLib.SOURCE_CONTINUE

    def update_window_list(self, records):
        previous = self.get_selected_window()
        previous_id = previous.get("id") if previous else None

        # The app's own window is never a lock target.
        records = [
            record for record in records
            if record.get("wm_class") != APP_ID
        ]

        self.window_records = records

        labels = []

        for record in records:
            wm_class = record.get("wm_class") or _("Aplikacja")
            app_name = wm_class.split(".")[-1]
            title = record.get("title") or _("(bez tytułu)")

            labels.append(f"{app_name} — {title}")

        if not labels:
            labels = [_("Brak dostępnych okien")]

        self.window_model = Gtk.StringList.new(labels)
        self.window_dropdown.set_model(self.window_model)

        self.window_dropdown.set_sensitive(bool(records))

        selected_index = 0

        if previous_id is not None:
            for index, record in enumerate(records):
                if record.get("id") == previous_id:
                    selected_index = index
                    break

        self.window_dropdown.set_selected(selected_index)
        self.update_selected_window_details()

    def get_selected_window(self):
        if not self.window_records:
            return None

        index = self.window_dropdown.get_selected()

        if index >= len(self.window_records):
            return None

        return self.window_records[index]

    def update_selected_window_details(self):
        record = self.get_selected_window()

        if record is None:
            self.window_details.set_text(
                _("Nie wybrano okna")
            )
            return

        self.window_details.set_text(
            _(
                "Wybrane okno:\nTytuł: {title}\nProces: {process}\n"
                "PID: {pid}\nID okna: {id}",
                title=record.get("title") or _("(bez tytułu)"),
                process=record.get("wm_class") or _("Nieznany"),
                pid=record.get("pid", "—"),
                id=record.get("id", "—"),
            )
        )

    def on_window_selection_changed(self, dropdown, param):
        self.update_selected_window_details()

    def on_refresh_clicked(self, button):
        self.refresh_windows()

    # ---------------------------------------------------------
    # Timer
    # ---------------------------------------------------------

    def on_preset_clicked(self, button, minutes):
        self.custom_time.set_value(minutes)

    def on_start_clicked(self, button):
        if self.timer_id is not None:
            return

        minutes = self.custom_time.get_value_as_int()
        self.total_seconds = minutes * 60
        self.remaining_seconds = self.total_seconds
        self.deadline = time.monotonic() + self.total_seconds

        self.start_button.set_sensitive(False)
        self.custom_time.set_sensitive(False)
        self.stop_button.set_sensitive(True)

        self.status_label.set_text(_("Odliczanie trwa"))
        self.update_timer()

        self.timer_id = GLib.timeout_add_seconds(
            1,
            self.on_timer_tick,
        )

        if self.lock_during_countdown.get_active():
            self.lock_selected_window_for_countdown()

        self.publish_status()

    def on_stop_clicked(self, button):
        # A running countdown is stopped only with the parent PIN.
        if self.deadline is not None and self.pin_manager.is_configured():
            self.ask_pin_to_stop()
            return

        self.stop_timer(_("Odliczanie zatrzymane"))

    def ask_pin_to_stop(self):
        entry = Gtk.PasswordEntry(
            placeholder_text=_("6-cyfrowy PIN"),
            activates_default=True,
        )

        dialog = Adw.AlertDialog(
            heading=_("PIN rodzica"),
            body=_("Podaj PIN rodzica, aby zatrzymać odliczanie "
                   "i zdjąć blokadę okna."),
            extra_child=entry,
        )
        dialog.add_response("cancel", _("Anuluj"))
        dialog.add_response("stop", _("Zatrzymaj odliczanie"))
        dialog.set_response_appearance(
            "stop", Adw.ResponseAppearance.DESTRUCTIVE
        )
        dialog.set_default_response("stop")
        dialog.set_close_response("cancel")

        def on_response(dialog, response):
            if response != "stop":
                return

            try:
                verified = self.pin_manager.verify_pin(entry.get_text())
            except (ValueError, RuntimeError) as error:
                self.status_label.set_text(
                    _("Odliczanie trwa — {error}", error=error_text(error))
                )
                return

            if verified:
                self.stop_timer(_("Odliczanie zatrzymane przez rodzica"))
            else:
                self.status_label.set_text(
                    _("Nieprawidłowy PIN — odliczanie trwa")
                )

        dialog.connect("response", on_response)
        self.stop_pin_dialog = (dialog, entry)
        dialog.present(self.window)
        entry.grab_focus()

    def stop_timer(self, message):
        if self.timer_id is not None:
            GLib.source_remove(self.timer_id)
            self.timer_id = None

        self.deadline = None
        self.remaining_seconds = 0

        self.timer_label.set_text("00:00")
        self.progress.set_fraction(0)
        self.status_label.set_text(message)

        self.start_button.set_sensitive(True)
        self.custom_time.set_sensitive(True)
        self.stop_button.set_sensitive(False)

        self.release_window_lock()
        self.publish_status()

    def update_timer(self):
        if self.deadline is None:
            return

        self.remaining_seconds = max(
            0,
            int(self.deadline - time.monotonic() + 0.999),
        )

        minutes, seconds = divmod(
            self.remaining_seconds,
            60,
        )

        self.timer_label.set_text(
            f"{minutes:02d}:{seconds:02d}"
        )

        elapsed = self.total_seconds - self.remaining_seconds

        fraction = (
            elapsed / self.total_seconds
            if self.total_seconds
            else 0
        )

        self.progress.set_fraction(
            min(1.0, max(0.0, fraction))
        )

    def on_timer_tick(self):
        self.update_timer()
        self.publish_status()

        if self.remaining_seconds <= 0:
            self.timer_id = None
            self.deadline = None
            self.release_window_lock()
            self.publish_status()

            self.start_button.set_sensitive(True)
            self.custom_time.set_sensitive(True)
            self.stop_button.set_sensitive(False)

            self.status_label.set_text(
                _("Czas minął — przekazuję polecenie blokady do GNOME")
            )

            self.lock_screen()
            return GLib.SOURCE_REMOVE

        return GLib.SOURCE_CONTINUE

    # ---------------------------------------------------------
    # Blokada ekranu
    # ---------------------------------------------------------

    def on_lock_clicked(self, button):
        self.lock_screen()

    def lock_screen(self):
        try:
            bus = Gio.bus_get_sync(
                Gio.BusType.SESSION,
                None,
            )

            bus.call_sync(
                "org.gnome.ScreenSaver",
                "/org/gnome/ScreenSaver",
                "org.gnome.ScreenSaver",
                "Lock",
                None,
                GLib.VariantType.new("()"),
                Gio.DBusCallFlags.NONE,
                5000,
                None,
            )

            self.status_label.set_text(
                _("Polecenie blokady ekranu przekazane do GNOME")
            )

        except Exception as error:
            self.status_label.set_text(
                _("Nie udało się zablokować ekranu: {error}", error=error)
            )



    def on_test_window_lock_clicked(self, button):
        record = self.get_selected_window()

        if record is None:
            self.window_status.set_text(_("Najpierw wybierz okno."))
            return

        if self.lock_token is not None:
            self.window_status.set_text(
                _("Blokada okna jest już aktywna.")
            )
            return

        try:
            if self.session_bus is None:
                self.session_bus = Gio.bus_get_sync(
                    Gio.BusType.SESSION,
                    None,
                )

            token = secrets.token_urlsafe(32)

            self.session_bus.call_sync(
                SHELL_BUS,
                SHELL_PATH,
                SHELL_INTERFACE,
                "LockWindow",
                GLib.Variant(
                    "(su)",
                    (token, int(record["id"])),
                ),
                GLib.VariantType.new("()"),
                Gio.DBusCallFlags.NONE,
                3000,
                None,
            )

            self.lock_token = token

            self.window_lock_timer_id = GLib.timeout_add_seconds(
                15,
                self.on_window_lock_timeout,
            )

            self.window_status.set_text(
                _("Blokada aktywna. Odblokowanie za 15 sekund.")
            )

        except Exception as error:
            self.lock_token = None
            self.window_status.set_text(
                _("Nie udało się uruchomić blokady: {error}", error=error)
            )

    def on_window_lock_timeout(self):
        self.window_lock_timer_id = None
        token = self.lock_token

        if token is None:
            return GLib.SOURCE_REMOVE

        try:
            state = json.loads(
                self.call_shell_extension("GetLockState")
            )

            if state.get("locked"):
                self.session_bus.call_sync(
                    SHELL_BUS,
                    SHELL_PATH,
                    SHELL_INTERFACE,
                    "UnlockWindow",
                    GLib.Variant("(s)", (token,)),
                    GLib.VariantType.new("()"),
                    Gio.DBusCallFlags.NONE,
                    3000,
                    None,
                )

            self.window_status.set_text(
                _("Blokada okna zakończona po 15 sekundach.")
            )

        except Exception as error:
            self.window_status.set_text(
                _("Zakończenie blokady: {error}", error=error)
            )

        finally:
            self.lock_token = None

        return GLib.SOURCE_REMOVE

    def release_window_lock(self):
        if self.window_lock_timer_id is not None:
            GLib.source_remove(self.window_lock_timer_id)
            self.window_lock_timer_id = None

        token = self.lock_token
        self.lock_token = None
        self.locked_window_label = None

        if token is None:
            return

        try:
            state = json.loads(
                self.call_shell_extension("GetLockState")
            )

            if state.get("locked"):
                self.session_bus.call_sync(
                    SHELL_BUS,
                    SHELL_PATH,
                    SHELL_INTERFACE,
                    "UnlockWindow",
                    GLib.Variant("(s)", (token,)),
                    GLib.VariantType.new("()"),
                    Gio.DBusCallFlags.NONE,
                    3000,
                    None,
                )

        except Exception as error:
            print(f"[Screen Time Protector] Unlock on shutdown: {error}")

    def lock_selected_window_for_countdown(self):
        record = self.get_selected_window()

        if record is None:
            self.window_status.set_text(
                _("Odliczanie bez blokady okna: nie wybrano okna.")
            )
            return

        if self.lock_token is not None:
            self.window_status.set_text(_("Blokada okna jest już aktywna."))
            return

        try:
            if self.session_bus is None:
                self.session_bus = Gio.bus_get_sync(
                    Gio.BusType.SESSION,
                    None,
                )

            token = secrets.token_urlsafe(32)

            self.session_bus.call_sync(
                SHELL_BUS,
                SHELL_PATH,
                SHELL_INTERFACE,
                "LockWindow",
                GLib.Variant("(su)", (token, int(record["id"]))),
                GLib.VariantType.new("()"),
                Gio.DBusCallFlags.NONE,
                3000,
                None,
            )

            self.lock_token = token
            self.locked_window_label = (
                record.get("title") or record.get("wm_class") or _("okno")
            )
            self.window_status.set_text(
                _(
                    "Okno zablokowane do końca odliczania: {window}",
                    window=self.locked_window_label,
                )
            )

        except Exception as error:
            self.lock_token = None
            self.window_status.set_text(
                _("Odliczanie bez blokady okna: {error}", error=error)
            )

    def publish_status(self):
        state = {
            "running": self.deadline is not None,
            "remaining": int(self.remaining_seconds),
            "total": int(self.total_seconds),
            "locked_window": (
                self.locked_window_label
                if self.lock_token is not None
                else None
            ),
        }
        self.status_action.set_state(
            GLib.Variant("s", json.dumps(state, ensure_ascii=False))
        )

    def on_close_request(self, window):
        # With the panel icon (extension) available, closing only hides
        # the window: the countdown keeps going and the icon reopens it.
        try:
            self.call_shell_extension("GetLockState")
        except Exception:
            return False

        window.set_visible(False)
        return True

    def on_quit_action(self, action, parameter):
        if self.deadline is not None:
            self.stop_timer(_("Odliczanie zatrzymane"))

        self.release_window_lock()
        self.quit()

    def on_application_shutdown(self, application):
        self.release_window_lock()


def main():
    app = ScreenTimeProtector()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
