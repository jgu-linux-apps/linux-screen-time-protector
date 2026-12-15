#!/usr/bin/env python3

import gi
import time

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, Gio, GLib


APP_ID = "pl.jgu.LinuxScreenTimeProtector"


class ScreenTimeProtector(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.timer_id = None
        self.deadline = None
        self.total_seconds = 0
        self.remaining_seconds = 0

    def do_activate(self):
        if hasattr(self, "window"):
            self.window.present()
            return

        self.build_ui()
        self.window.present()

    def build_ui(self):
        self.window = Adw.ApplicationWindow(
            application=self,
            title="Linux Screen Time Protector",
            default_width=560,
            default_height=650,
        )

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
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
        toolbar.set_content(clamp)
        self.window.set_content(toolbar)

        # Nagłówek
        heading = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=5,
        )
        heading.set_margin_bottom(4)

        title = Gtk.Label(label="Czas przed ekranem")
        title.add_css_class("title-1")
        title.set_halign(Gtk.Align.START)

        subtitle = Gtk.Label(
            label="Prosta kontrola czasu korzystania z komputera"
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
        timer_card.set_margin_top(4)
        timer_card.set_margin_bottom(4)
        timer_card.set_halign(Gtk.Align.FILL)

        timer_content = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12,
        )
        timer_content.set_margin_top(22)
        timer_content.set_margin_bottom(22)
        timer_content.set_margin_start(20)
        timer_content.set_margin_end(20)

        timer_caption = Gtk.Label(label="POZOSTAŁY CZAS")
        timer_caption.add_css_class("caption")
        timer_caption.add_css_class("dim-label")

        self.timer_label = Gtk.Label(label="30:00")
        self.timer_label.add_css_class("timer-display")

        self.progress = Gtk.ProgressBar()
        self.progress.set_fraction(0)
        self.progress.set_show_text(False)

        self.status_label = Gtk.Label(
            label="Wybierz czas i rozpocznij odliczanie"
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
        duration_title = Gtk.Label(label="Ustaw czas")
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
            button = Gtk.Button(label=f"{minutes} min")
            button.add_css_class("pill")
            button.connect("clicked", self.on_preset_clicked, minutes)
            presets.append(button)

        root.append(presets)

        custom_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=12,
        )
        custom_label = Gtk.Label(label="Własny czas (minuty)")
        custom_label.set_halign(Gtk.Align.START)
        custom_label.set_hexpand(True)

        self.custom_time = Gtk.SpinButton.new_with_range(1, 240, 1)
        self.custom_time.set_value(30)
        self.custom_time.set_numeric(True)
        self.custom_time.set_width_chars(5)

        custom_row.append(custom_label)
        custom_row.append(self.custom_time)
        root.append(custom_row)

        # Sterowanie
        controls = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10,
        )
        controls.set_homogeneous(True)

        self.start_button = Gtk.Button(label="Rozpocznij")
        self.start_button.add_css_class("suggested-action")
        self.start_button.add_css_class("pill")
        self.start_button.connect("clicked", self.on_start_clicked)

        self.stop_button = Gtk.Button(label="Zatrzymaj")
        self.stop_button.add_css_class("pill")
        self.stop_button.set_sensitive(False)
        self.stop_button.connect("clicked", self.on_stop_clicked)

        controls.append(self.start_button)
        controls.append(self.stop_button)
        root.append(controls)

        # Blokada ręczna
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

        lock_title = Gtk.Label(label="Blokada ekranu")
        lock_title.add_css_class("title-3")
        lock_title.set_halign(Gtk.Align.START)

        lock_description = Gtk.Label(
            label="Możesz w dowolnym momencie zablokować ekran "
                  "za pomocą systemowego mechanizmu GNOME."
        )
        lock_description.add_css_class("dim-label")
        lock_description.set_wrap(True)
        lock_description.set_halign(Gtk.Align.START)
        lock_description.set_xalign(0)

        self.lock_button = Gtk.Button(label="Zablokuj ekran teraz")
        self.lock_button.add_css_class("pill")
        self.lock_button.connect("clicked", self.on_lock_clicked)

        lock_content.append(lock_title)
        lock_content.append(lock_description)
        lock_content.append(self.lock_button)
        lock_card.append(lock_content)
        root.append(lock_card)

        # Informacja o kolejnej funkcji
        future = Gtk.Label(
            label="Blokowanie wybranego okna aplikacji — kolejny etap rozwoju"
        )
        future.add_css_class("dim-label")
        future.add_css_class("caption")
        future.set_wrap(True)
        future.set_justify(Gtk.Justification.CENTER)
        root.append(future)

        self.load_css()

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

        self.status_label.set_text("Odliczanie trwa")
        self.update_timer()
        self.timer_id = GLib.timeout_add_seconds(1, self.on_timer_tick)

    def on_stop_clicked(self, button):
        self.stop_timer("Odliczanie zatrzymane")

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

    def update_timer(self):
        if self.deadline is None:
            return

        self.remaining_seconds = max(
            0,
            int(self.deadline - time.monotonic() + 0.999),
        )

        minutes, seconds = divmod(self.remaining_seconds, 60)
        self.timer_label.set_text(f"{minutes:02d}:{seconds:02d}")

        elapsed = self.total_seconds - self.remaining_seconds
        fraction = elapsed / self.total_seconds if self.total_seconds else 0
        self.progress.set_fraction(min(1.0, max(0.0, fraction)))

    def on_timer_tick(self):
        self.update_timer()

        if self.remaining_seconds <= 0:
            self.timer_id = None
            self.deadline = None
            self.start_button.set_sensitive(True)
            self.custom_time.set_sensitive(True)
            self.stop_button.set_sensitive(False)
            self.status_label.set_text(
                "Czas minął — przekazuję polecenie blokady do GNOME"
            )
            self.lock_screen()
            return GLib.SOURCE_REMOVE

        return GLib.SOURCE_CONTINUE

    def on_lock_clicked(self, button):
        self.lock_screen()

    def lock_screen(self):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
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
                "Polecenie blokady ekranu przekazane do GNOME"
            )
        except Exception as error:
            self.status_label.set_text(
                f"Nie udało się zablokować ekranu: {error}"
            )


def main():
    app = ScreenTimeProtector()
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
