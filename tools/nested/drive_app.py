#!/usr/bin/env python3
"""Test driver for the nested test shell ONLY: runs the real app and, once its
window list is loaded, selects the window of WM_CLASS argv[1] and presses
"Rozpocznij" with a countdown of argv[2] minutes, as a user would.
With argv[3] == "stop-pin" it then presses "Zatrzymaj" and answers the PIN
dialog first with a wrong PIN, then with the PIN from argv[4] (a file)."""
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
    return GLib.SOURCE_REMOVE


GLib.timeout_add_seconds(4, drive)
raise SystemExit(app.run(None))
