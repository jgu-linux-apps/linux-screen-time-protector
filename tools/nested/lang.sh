#!/usr/bin/env bash
# Language scenario (SCENARIO=lang): Settings switches app and extension between Polish and English.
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
SCHEMA=org.gnome.shell.extensions.linux-screen-time-protector
GS="gsettings --schemadir $XDG_DATA_HOME/gnome-shell/extensions/$UUID/schemas"
$GS set $SCHEMA language system; $GS set $SCHEMA theme light
labels() { ev "$EXT const out = []; const walk = a => { if (a instanceof St.Label && a.visible && a.text) out.push(a.text); for (const c of a.get_children()) walk(c); }; walk($1); return out.join(' | ')"; }
menu() { labels "x._indicator.menu.box"; }
ev "Main.overview.hide(); return true" >/dev/null; sleep 1
export WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
GDK_BACKEND=wayland gnome-calculator > /dev/null 2>&1 &
sleep 3
GDK_BACKEND=wayland python3 "$ROOT/tools/nested/drive_app.py" org.gnome.Calculator 5 lang > "$OUT/app-l.log" 2>&1 &
sleep 6
echo "menu (Polish, system language pl_PL): $(menu)"
shot 30-app-polish
sleep 5
echo "language key after Settings: $($GS get $SCHEMA language), theme: $($GS get $SCHEMA theme)"
shot 31-app-english-settings
echo "menu (English): $(menu)"
ev "$EXT x._indicator.menu.open(); return true" >/dev/null; sleep 1; shot 32-tray-english
ev "$EXT x._indicator.menu.close(); x._showParentPanel(); return true" >/dev/null; sleep 1.5
echo "PIN dialog (English): $(labels 'x._parentDialog')"
for digit in 9 9 9 9 9 9; do key "Clutter.KEY_$digit"; done
key Clutter.KEY_Return; sleep 3
echo "wrong PIN (English): $(labels 'x._parentDialog')"
shot 33-pin-english
ev "$EXT x._parentDialog?.close(); return true" >/dev/null; sleep 1
echo "lock state: $(lockstate)"
sleep 9
echo "language key back: $($GS get $SCHEMA language)"
echo "menu (Polish again): $(menu)"
shot 34-app-polish-dark
grep driver "$OUT/app-l.log"
grep -iE "JS ERROR|TypeError|St-WARNING|Screen Time" "$OUT/shell.log" | head -20
echo "== app log"; grep -v driver "$OUT/app-l.log" | grep -viE "Gdk-Message|Wayland|potok" | head
quit_app; sleep 2
