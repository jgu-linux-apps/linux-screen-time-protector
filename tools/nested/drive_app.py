#!/usr/bin/env python3
"""Test driver for the nested test shell ONLY: runs the real app and, once its
window list is loaded, selects the window of WM_CLASS argv[1] and presses
"Rozpocznij" with a countdown of argv[2] minutes, as a user would.
With argv[3] == "stop-pin" it then presses "Zatrzymaj" and answers the PIN
dialog first with a wrong PIN, then with the PIN from argv[4] (a file).
With argv[3] == "lang" it opens Settings and switches the language to English,
the theme to Aurora Dark, then (after 12 s) the language back to Polish."""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src")
sys.path.insert(0, ROOT)

from gi.repository import GLib  # noqa: E402

import main  # noqa: E402

WM_CLASS, MINUTES = sys.argv[1], int(sys.argv[2])
MODE = sys.argv[3] if len(sys.argv) > 3 else ""
app = main.ScreenTimeProtector()


def log(*args):
    print("driver:", *args, flush=True)


def stop_with_pin():
    app.stop_button.emit("clicked")
    log("after Zatrzymaj: running =", app.deadline is not None)
    dialog, entry = app.stop_pin_dialog
    entry.set_text("999999")
    dialog.emit("response", "stop")
    log("wrong PIN: running =", app.deadline is not None, "|", app.status_label.get_text())
    app.stop_button.emit("clicked")
    dialog, entry = app.stop_pin_dialog
    entry.set_text(open(sys.argv[4]).read().strip())
    dialog.emit("response", "stop")
    log("right PIN: running =", app.deadline is not None, "| lock token:", app.lock_token)
    return GLib.SOURCE_REMOVE


def texts(stage):
    log(stage, "| lang:", main.i18n_language(), "| start:", app.start_button.get_label(),
        "| stop sensitive:", app.stop_button.get_sensitive(),
        "| running:", app.deadline is not None,
        "| status:", app.status_label.get_text(),
        "| window:", app.window_status.get_text(),
        "| timer:", app.timer_label.get_text())


def switch_language():
    texts("before")
    app.show_settings()
    language_row, theme_row = app.settings_rows
    language_row.set_selected(2)   # English
    GLib.timeout_add(1500, after_english)
    return GLib.SOURCE_REMOVE


def after_english():
    texts("english")
    language_row, theme_row = app.settings_rows
    log("settings dialog title:", app.settings_dialog.get_title(),
        "| rows:", language_row.get_title(), "/", theme_row.get_title(),
        "| language row selected:", language_row.get_selected())
    theme_row.set_selected(1)      # Aurora Dark
    GLib.timeout_add_seconds(12, back_to_polish)
    return GLib.SOURCE_REMOVE


def back_to_polish():
    app.settings_rows[0].set_selected(1)   # Polski
    GLib.timeout_add(1500, lambda: texts("polish") or GLib.SOURCE_REMOVE)
    return GLib.SOURCE_REMOVE


def drive():
    for index, record in enumerate(app.window_records):
        if record.get("wm_class") == WM_CLASS:
            app.window_dropdown.set_selected(index)
            break
    else:
        log(f"no window {WM_CLASS} in {app.window_records}")
        return GLib.SOURCE_REMOVE
    log("own window listed:", any(r.get("wm_class") == main.APP_ID for r in app.window_records))
    app.custom_time.set_value(MINUTES)
    app.start_button.emit("clicked")
    log("started;", app.window_status.get_text())
    if MODE == "stop-pin":
        GLib.timeout_add_seconds(3, stop_with_pin)
    if MODE == "lang":
        GLib.timeout_add_seconds(3, switch_language)
    return GLib.SOURCE_REMOVE


GLib.timeout_add_seconds(4, drive)
raise SystemExit(app.run(None))
