#!/usr/bin/env bash
# Countdown + window lock + panel icon scenario (SCENARIO=tray), inside run.sh's private session.
set -uo pipefail
OUT=$1; ROOT=$2
UUID=linux-screen-time-protector@jgu
export NO_AT_BRIDGE=1 GTK_A11Y=none LANG=pl_PL.UTF-8
gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell enabled-extensions "['stp-test-helper@jgu', '$UUID']"
gnome-shell --headless --virtual-monitor 1366x768 > "$OUT/shell.log" 2>&1 &
cleanup() { kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; }
trap cleanup EXIT
for _ in $(seq 60); do
    gdbus introspect --session -d org.jgu.StpTest -o /org/jgu/StpTest >/dev/null 2>&1 && break
    sleep 0.5
done
ev() { gdbus call --session -d org.jgu.StpTest -o /org/jgu/StpTest -m org.jgu.StpTest.Eval "$1" | sed -e "s/^('//" -e "s/',)$//"; }
shot() { gdbus call --session -d org.jgu.StpTest -o /org/jgu/StpTest -m org.jgu.StpTest.Screenshot "$OUT/shots/$1.png" >/dev/null; echo "shot $1"; }
KB='global._stpKeyboard ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE); const k = global._stpKeyboard; const t = GLib.get_monotonic_time();'
key() {
    ev "$KB k.notify_keyval(t, $1, Clutter.KeyState.PRESSED); return true" >/dev/null
    ev "$KB k.notify_keyval(t, $1, Clutter.KeyState.RELEASED); return true" >/dev/null; sleep 0.1
}
EXT="const e = Main.extensionManager.lookup('$UUID'); const x = e?.stateObj;"
lockstate() { gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell/Extensions/LinuxScreenTimeProtector -m org.gnome.Shell.Extensions.LinuxScreenTimeProtector.GetLockState; }
quit_app() { gdbus call --session -d pl.jgu.LinuxScreenTimeProtector -o /pl/jgu/LinuxScreenTimeProtector -m org.gtk.Actions.Activate quit '[]' '{}' >/dev/null 2>&1; }
running() { gdbus call --session -d org.freedesktop.DBus -o /org/freedesktop/DBus -m org.freedesktop.DBus.NameHasOwner pl.jgu.LinuxScreenTimeProtector; }
focused() { ev "return global.display.focus_window?.get_wm_class() ?? null"; }
win() { echo "global.get_window_actors().map(a => a.meta_window).find(w => w.get_wm_class() === '$1')"; }
ev "Main.overview.hide(); return true" >/dev/null; sleep 1
export WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
GDK_BACKEND=wayland gnome-calculator > /dev/null 2>&1 &
GDK_BACKEND=wayland gnome-text-editor --standalone > /dev/null 2>&1 &
sleep 4
echo "indicator before app: $(ev "$EXT return Boolean(x._indicator)")"

echo "== phase A: start locks the text editor; Zakończ needs the PIN"
GDK_BACKEND=wayland python3 "$ROOT/tools/nested/drive_app.py" org.gnome.TextEditor 1 > "$OUT/app-a.log" 2>&1 &
sleep 9
cat "$OUT/app-a.log" | grep driver
echo "lock state: $(lockstate)"
echo "indicator: $(ev "$EXT return [Boolean(x._indicator), x._panelTime?.visible, x._panelTime?.text, x._menuLocked?.text]")"
echo "focused: $(focused)"
ev "const w = $(win org.gnome.Calculator); w.activate(global.get_current_time()); return true" >/dev/null; sleep 1
echo "focused after activating the calculator: $(focused)"
shot 20-countdown-locked
ev "const w = $(win pl.jgu.LinuxScreenTimeProtector); w.delete(global.get_current_time()); return true" >/dev/null; sleep 1.5
echo "after closing the app window: running=$(running), app window shown=$(ev "return global.get_window_actors().some(a => a.meta_window.get_wm_class() === 'pl.jgu.LinuxScreenTimeProtector')")"
ev "$EXT x._indicator.menu.open(); return true" >/dev/null; sleep 1; shot 21-tray-menu
ev "$EXT x._indicator.menu.close(); x._requestAppQuit(); return true" >/dev/null; sleep 1.5
echo "quit asks for PIN: $(ev "$EXT return x._parentDialog?.contentLayout.get_children()[2]?.text ?? null")"
shot 22-quit-pin
for digit in $(grep -o . "$OUT/test-pin"); do key "Clutter.KEY_$digit"; done
key Clutter.KEY_Return; sleep 4
echo "after PIN: running=$(running), lock state: $(lockstate), indicator: $(ev "$EXT return Boolean(x._indicator)")"

echo "== phase C: closing the locked calculator opens it again and locks the new window"
GDK_BACKEND=wayland python3 "$ROOT/tools/nested/drive_app.py" org.gnome.Calculator 5 > "$OUT/app-c.log" 2>&1 &
APP_C=$!
sleep 9
grep driver "$OUT/app-c.log"
echo "lock state: $(lockstate)"
ev "const w = $(win org.gnome.Calculator); w.delete(global.get_current_time()); return true" >/dev/null
sleep 0.4; echo "right after closing: $(lockstate)"
sleep 4
echo "4 s later: $(lockstate)"
echo "calculator windows: $(ev "return global.get_window_actors().filter(a => a.meta_window.get_wm_class() === 'org.gnome.Calculator').length"), focused: $(focused)"
shot 24-relocked
quit_app; sleep 2
echo "after the app quit: $(lockstate)"

echo "== phase E: Zatrzymaj needs the PIN"
GDK_BACKEND=wayland python3 "$ROOT/tools/nested/drive_app.py" org.gnome.TextEditor 5 stop-pin "$OUT/test-pin" > "$OUT/app-e.log" 2>&1 &
APP_E=$!
sleep 9
shot 25-stop-pin-dialog
sleep 3
grep driver "$OUT/app-e.log"
echo "lock state: $(lockstate)"
quit_app; sleep 2

echo "== phase D: a locked window whose app cannot be reopened -> whole screen locked"
GDK_BACKEND=wayland python3 -c "
import gi; gi.require_version('Gtk', '4.0'); from gi.repository import Gtk
app = Gtk.Application(application_id='test.NoDesktopFile')
app.connect('activate', lambda a: Gtk.ApplicationWindow(application=a, title='Bez pliku desktop').present())
app.run(None)" > /dev/null 2>&1 &
sleep 3
GDK_BACKEND=wayland python3 "$ROOT/tools/nested/drive_app.py" test.NoDesktopFile 5 > "$OUT/app-d.log" 2>&1 &
sleep 9
grep driver "$OUT/app-d.log"
echo "lock state: $(lockstate)"
ev "const w = $(win test.NoDesktopFile); w.delete(global.get_current_time()); return true" >/dev/null; sleep 3
echo "screen locked: $(ev "return Main.screenShield.locked")"
grep -iE "JS ERROR|TypeError|St-WARNING|Screen Time" "$OUT/shell.log" | head -20
echo "== app logs"; grep -v driver "$OUT"/app-*.log | grep -viE "Gdk-Message|Wayland|potok" | head
