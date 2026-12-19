"""Polish (source) and English texts of the app.

The language comes from the shared GSettings key "language" (system, pl, en)
of the GNOME Shell extension's schema, the same key the parent panel uses.
"system" means Polish when the session language is Polish, else English.
"""
import os
import re

_lang = "pl"


def system_language():
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return "pl" if value.split(":")[0].lower().startswith("pl") else "en"
    return "en"


def set_language(setting):
    global _lang
    _lang = setting if setting in ("pl", "en") else system_language()
    return _lang


def language():
    return _lang


def _(text, **values):
    if _lang == "en":
        text = EN.get(text, text)
    return text.format(**values) if values else text


EN = {
    "Czas przed ekranem": "Screen time",
    "Prosta kontrola czasu korzystania z komputera": "Simple control of computer time",
    "POZOSTAŁY CZAS": "TIME LEFT",
    "Wybierz czas i rozpocznij odliczanie": "Choose a time and start the countdown",
    "Ustaw czas": "Set the time",
    "{minutes} min": "{minutes} min",
    "Własny czas (minuty)": "Custom time (minutes)",
    "Rozpocznij": "Start",
    "Zatrzymaj": "Stop",
    "Blokada aplikacji": "App lock",
    "Wybierz otwarte okno aplikacji, które chcesz objąć blokadą.":
        "Choose the open app window you want to lock.",
    "Dostępne okna": "Open windows",
    "Ładowanie listy okien...": "Loading the window list...",
    "Odśwież listę okien": "Refresh the window list",
    "Nie wybrano okna": "No window chosen",
    "Oczekiwanie na połączenie z GNOME": "Waiting for GNOME",
    "Zablokuj wybrane okno na czas odliczania": "Lock the chosen window during the countdown",
    "Zablokuj wybrane okno (test 15 s)": "Lock the chosen window (15 s test)",
    "Blokada ekranu": "Screen lock",
    "Możesz w dowolnym momencie zablokować ekran za pomocą systemowego mechanizmu GNOME.":
        "You can lock the screen at any time with the GNOME screen lock.",
    "Zablokuj ekran teraz": "Lock the screen now",
    "PIN rodzica": "Parent PIN",
    "Błąd konfiguracji PIN-u: {error}": "Parent PIN setup error: {error}",
    "Konfiguracja niedostępna": "Setup unavailable",
    "PIN rodzica jest skonfigurowany.": "The parent PIN is set.",
    "Zmień PIN": "Change PIN",
    "Ustaw PIN, aby zabezpieczyć panel rodzica.": "Set a PIN to protect the parent panel.",
    "Ustaw PIN rodzica": "Set the parent PIN",
    "Błąd konfiguracji PIN-u": "Parent PIN setup error",
    "Nie można bezpiecznie odczytać konfiguracji PIN-u.\n\n{message}\n\nAplikacja zostanie zamknięta.":
        "The parent PIN setup cannot be read safely.\n\n{message}\n\nThe app will close.",
    "Zamknij aplikację": "Close the app",
    "Zmień PIN rodzica": "Change the parent PIN",
    "Ustaw sześciocyfrowy PIN rodzica.": "Set a six-digit parent PIN.",
    "Podaj aktualny PIN i ustaw nowy.": "Enter the current PIN and set a new one.",
    "Aktualny PIN": "Current PIN",
    "Nowy PIN — 6 cyfr": "New PIN — 6 digits",
    "Powtórz nowy PIN": "Repeat the new PIN",
    "Anuluj": "Cancel",
    "Zapisz PIN": "Save PIN",
    "Nieprawidłowy format listy okien": "Invalid window list format",
    "Połączono z GNOME • Dostępne okna: {count}": "Connected to GNOME • Open windows: {count}",
    "Brak połączenia z rozszerzeniem GNOME": "No connection to the GNOME extension",
    "Lista okien jest niedostępna.": "The window list is not available.",
    "Nie można pobrać okien: {error}": "Cannot get the windows: {error}",
    "Aplikacja": "App",
    "(bez tytułu)": "(untitled)",
    "Brak dostępnych okien": "No open windows",
    "Nieznany": "Unknown",
    "Wybrane okno:\nTytuł: {title}\nProces: {process}\nPID: {pid}\nID okna: {id}":
        "Chosen window:\nTitle: {title}\nProcess: {process}\nPID: {pid}\nWindow ID: {id}",
    "Odliczanie trwa": "Counting down",
    "Odliczanie zatrzymane": "Countdown stopped",
    "6-cyfrowy PIN": "6-digit PIN",
    "Podaj PIN rodzica, aby zatrzymać odliczanie i zdjąć blokadę okna.":
        "Enter the parent PIN to stop the countdown and release the window lock.",
    "Zatrzymaj odliczanie": "Stop the countdown",
    "Odliczanie trwa — {error}": "Still counting down — {error}",
    "Odliczanie zatrzymane przez rodzica": "Countdown stopped by a parent",
    "Nieprawidłowy PIN — odliczanie trwa": "Wrong PIN — still counting down",
    "Czas minął — przekazuję polecenie blokady do GNOME": "Time is up — asking GNOME to lock the screen",
    "Polecenie blokady ekranu przekazane do GNOME": "GNOME was asked to lock the screen",
    "Nie udało się zablokować ekranu: {error}": "Could not lock the screen: {error}",
    "Najpierw wybierz okno.": "Choose a window first.",
    "Blokada okna jest już aktywna.": "A window lock is already active.",
    "Blokada aktywna. Odblokowanie za 15 sekund.": "Lock active. Released in 15 seconds.",
    "Nie udało się uruchomić blokady: {error}": "Could not start the lock: {error}",
    "Blokada okna zakończona po 15 sekundach.": "Window lock ended after 15 seconds.",
    "Zakończenie blokady: {error}": "Ending the lock: {error}",
    "Odliczanie bez blokady okna: nie wybrano okna.": "Countdown without a window lock: no window chosen.",
    "Okno zablokowane do końca odliczania: {window}": "Window locked until the countdown ends: {window}",
    "okno": "window",
    "Odliczanie bez blokady okna: {error}": "Countdown without a window lock: {error}",
    # Settings
    "Ustawienia": "Settings",
    "Menu główne": "Main menu",
    "Wygląd": "Appearance",
    "Motyw": "Theme",
    "Aurora Light i Aurora Dark, wspólne z panelem rodzica":
        "Aurora Light and Aurora Dark, shared with the parent panel",
    "Język": "Language",
    "Język aplikacji i panelu rodzica": "Language of the app and the parent panel",
    "Systemowy": "System",
    "Ustawienia są niedostępne: brak rozszerzenia GNOME.":
        "Settings are not available: the GNOME extension is missing.",
    # PIN manager
    "PIN musi składać się z dokładnie 6 cyfr": "The PIN must have exactly 6 digits",
    "Podane kody PIN nie są identyczne": "The PINs do not match",
    "PIN został już skonfigurowany": "The PIN is already set",
    "PIN nie został jeszcze skonfigurowany": "The PIN is not set yet",
    "Zbyt wiele błędnych prób. Spróbuj ponownie za {remaining} s.":
        "Too many wrong attempts. Try again in {remaining} s.",
    "Nowe kody PIN nie są identyczne": "The new PINs do not match",
    "Aktualny PIN jest nieprawidłowy": "The current PIN is wrong",
    "Katalog konfiguracji nie może być dowiązaniem symbolicznym":
        "The settings folder must not be a symbolic link",
    "Plik PIN-u nie może być dowiązaniem symbolicznym": "The PIN file must not be a symbolic link",
    "Nieprawidłowy typ pliku PIN-u": "Invalid PIN file type",
    "Plik PIN-u należy do innego użytkownika": "The PIN file belongs to another user",
    "Nieprawidłowa konfiguracja PIN-u": "Invalid PIN setup",
}


def retranslate(text):
    """Shows a fixed (unformatted) text, from either language, in the current one."""
    if text in EN:
        return _(text)
    for polish, english in EN.items():
        if english == text:
            return _(polish)
    return text


def error_text(error):
    """A message from pin_manager (always Polish) in the current language."""
    text = str(error)
    if _lang != "en":
        return text
    match = re.fullmatch(r"Zbyt wiele błędnych prób\. Spróbuj ponownie za (\d+) s\.", text)
    if match:
        return _("Zbyt wiele błędnych prób. Spróbuj ponownie za {remaining} s.",
                 remaining=match.group(1))
    return EN.get(text, text)
