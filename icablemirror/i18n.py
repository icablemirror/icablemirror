"""Komunikaty programu: polskie w polskim Windows, w pozostałych angielskie."""

from __future__ import annotations

import ctypes

_POLISH = 0x15  # podstawowy identyfikator języka w LANGID

ENGLISH = {
    "Usługa Apple nie działa. Naciśnij Enter, aby otworzyć Apple Devices": "The Apple service is not running. Press Enter to open Apple Devices",
    "Usługa Apple nie działa. Uruchom iTunes": "The Apple service is not running. Start iTunes",
    "Brak Apple Devices. Naciśnij Enter, aby otworzyć stronę w Microsoft Store": "Apple Devices is not installed. Press Enter to open its Microsoft Store page",
    "Windows widzi iPhone'a, ale brakuje sterownika Apple. Podłącz telefon ponownie": "Windows sees the iPhone, but the Apple driver is missing. Reconnect the phone",
    "Szukam iPhone'a...": "Looking for an iPhone...",
    "Podłącz iPhone'a kablem USB": "Connect your iPhone with a USB cable",
    "Przygotowuję iPhone'a...": "Preparing your iPhone...",
    "Łączę z ekranem...": "Connecting to the screen...",
    "Błąd połączenia, ponawiam...": "Connection error, retrying...",
    "Utracono połączenie, ponawiam...": "Connection lost, retrying...",
    "Przygotowanie trwa zbyt długo, ponawiam...": "Preparation is taking too long, retrying...",
    "Włącz tryb dewelopera na iPhonie: Ustawienia > Prywatność i ochrona > Tryb dewelopera": "Turn on Developer Mode on your iPhone: Settings > Privacy & Security > Developer Mode",
    "Zamknij Aparat lub Dyktafon na iPhonie": "Close Camera or Voice Memos on your iPhone",
    "Odblokuj iPhone'a i wybierz Zaufaj": "Unlock your iPhone and tap Trust",
    "Odblokuj iPhone'a": "Unlock your iPhone",
    "Wymagany jest iOS 27 lub nowszy": "iOS 27 or later is required",
    "Skopiowano z iPhone'a": "Copied from iPhone",
    "Obsługiwany jest tylko tekst": "Only text is supported",
    "Schowek iPhone'a jest pusty": "The iPhone clipboard is empty",
    "Dźwięk włączony": "Sound on",
    "Dźwięk wyłączony": "Sound off",
    "Okno zawsze na wierzchu": "Window always on top",
    "Okno nie jest już na wierzchu": "Window no longer on top",
    "Zapisano w folderze Obrazy": "Saved to your Pictures folder",
    "Nie udało się pobrać schowka": "Could not get the clipboard",
    "Schowek Windows jest zajęty, spróbuj ponownie": "The Windows clipboard is busy, try again",
    "Nie udało się zapisać zrzutu ekranu": "Could not save the screenshot",
    "Windows nie pozwolił otworzyć tej aplikacji": "Windows did not allow this app to open",
    "Sieć podmienia certyfikaty (częste w firmach). Spróbuj innej sieci lub zapytaj dział IT": "This network replaces certificates (common at work). Try another network or ask your IT department",
    "Serwer proxy blokuje połączenie z Apple. Spróbuj innej sieci lub zapytaj dział IT": "A proxy server is blocking the connection to Apple. Try another network or ask your IT department",
    "Serwer Apple odmówił przygotowania iPhone'a. Spróbuj ponownie później": "Apple's server refused to prepare this iPhone. Try again later",
    "Brak połączenia z serwerem Apple. Sprawdź internet": "Cannot reach Apple's server. Check your internet connection",
    "Usługa Apple nie odpowiada. Odłącz i podłącz iPhone'a albo uruchom ponownie komputer": "The Apple service is not responding. Reconnect your iPhone or restart the PC",
    "Nie udało się przygotować iPhone'a, ponawiam...": "Could not prepare your iPhone, retrying...",
    "iPhone nie wysyła obrazu. Odblokuj go, łączę ponownie...": "Your iPhone is not sending a picture. Unlock it, reconnecting...",
    "Ekran główny": "Home Screen",
    "Przełącznik aplikacji": "App Switcher",
    "Włącz dźwięk": "Turn sound on",
    "Wyłącz dźwięk": "Turn sound off",
    "Pobierz tekst ze schowka": "Copy text from iPhone",
    "Zrzut ekranu": "Screenshot",
    "Zablokuj telefon": "Lock the phone",
    "Odepnij okno z wierzchu": "Stop keeping window on top",
    "Pełny ekran": "Full screen",
    "Zamknij pełny ekran": "Exit full screen",
}


def is_polish() -> bool:
    return ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == _POLISH


_polish = is_polish()


def tr(text: str) -> str:
    return text if _polish else ENGLISH[text]
