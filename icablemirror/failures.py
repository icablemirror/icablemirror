"""Zamienia log procesu pomocniczego na wskazówkę, z którą użytkownik może coś zrobić."""

from __future__ import annotations

import re

from .i18n import tr

_ANSI = re.compile(r"\x1b\[[0-9;]*m")

DEVELOPER_MODE_OFF = tr("Włącz tryb dewelopera na iPhonie: Ustawienia > Prywatność i ochrona > Tryb dewelopera")

# Przygotowanie telefonu wymaga serwera Apple. Przyczyna bywa w środku długiego śladu błędu, więc szukamy w całości.
_NETWORK = (
    ("certificate verify failed", tr("Sieć podmienia certyfikaty (częste w firmach). Spróbuj innej sieci lub zapytaj dział IT")),
    ("proxyerror", tr("Serwer proxy blokuje połączenie z Apple. Spróbuj innej sieci lub zapytaj dział IT")),
    ("signing server (tss) refused", tr("Serwer Apple odmówił przygotowania iPhone'a. Spróbuj ponownie później")),
    ("getaddrinfo failed", tr("Brak połączenia z serwerem Apple. Sprawdź internet")),
    ("failed to resolve", tr("Brak połączenia z serwerem Apple. Sprawdź internet")),
    ("max retries exceeded", tr("Brak połączenia z serwerem Apple. Sprawdź internet")),
    ("failed to query developerdiskimage", tr("Brak połączenia z serwerem Apple. Sprawdź internet")),
)
_PHONE = (
    ("developer mode", DEVELOPER_MODE_OFF),
    ("camera", tr("Zamknij Aparat lub Dyktafon na iPhonie")),
    ("microphone", tr("Zamknij Aparat lub Dyktafon na iPhonie")),
    ("trust", tr("Odblokuj iPhone'a i wybierz Zaufaj")),
    ("pair", tr("Odblokuj iPhone'a i wybierz Zaufaj")),
    ("passcode", tr("Odblokuj iPhone'a")),
    ("locked", tr("Odblokuj iPhone'a")),
    ("ios 27", tr("Wymagany jest iOS 27 lub nowszy")),
)


def explain(output: str, default: str) -> tuple[str, str]:
    """Ostatni błąd do logu programu i wskazówka do okna."""
    text = _ANSI.sub("", output)
    errors = [line for line in text.splitlines() if " ERROR " in line or "Error" in line]
    message = errors[-1].strip() if errors else "proces zakończył się"
    for hints, searched in ((_NETWORK, text.lower()), (_PHONE, message.lower())):
        for key, hint in hints:
            if key in searched:
                return message, hint
    return message, default
