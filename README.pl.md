# iCableMirror

[English](README.md) | Polski

Ekran iPhone'a w oknie Windows, ze sterowaniem myszą i klawiaturą. Odpowiednik scrcpy dla iOS.
Bez jailbreaka, bez Maca i bez instalowania czegokolwiek na telefonie.

## Wymagania

### iPhone

- **iOS 27 lub nowszy.** Starsze wersje nie wysyłają obrazu i nie da się tego obejść.
- **Włączony tryb dewelopera:** Ustawienia > Prywatność i ochrona > Tryb dewelopera. Telefon uruchomi się ponownie.
  Bez tego obraz nie zadziała. iOS często ukrywa tę opcję: wtedy podłącz telefon i uruchom program, a on ją odsłoni.
- Potwierdzone pytanie **Zaufaj temu komputerowi** po pierwszym podłączeniu.
- Telefon odblokowany przy łączeniu.
- Zamknięte aplikacje używające kamery lub mikrofonu (Aparat, Dyktafon). iOS nie pozwala na jedno i drugie naraz.

### Komputer

- Windows 10 lub 11, 64-bit.
- **Apple Devices** z Microsoft Store (albo iTunes). Dostarcza sterownik USB.
- Python 3.12, 64-bit: tylko przy uruchamianiu ze źródeł. `iCableMirror.exe` go nie potrzebuje.
- Kabel USB z transmisją danych, nie tylko do ładowania.
- **Internet przy pierwszym uruchomieniu** i po każdym restarcie telefonu: aplikacja pobiera obraz deweloperski
  i podpisuje go na serwerze Apple.

Nie są potrzebne: uprawnienia administratora, konto deweloperskie Apple ani rozszerzenie HEVC ze sklepu.

## Wersja przenośna

Folder `dist\iCableMirror` działa bez instalacji: wystarczy go skopiować i uruchomić `iCableMirror.exe`. Buduje go
`build.bat` (po `install.bat`). `tools\package.ps1` składa pliki wydania w `dist\release`, a `site\build-site.ps1` stronę w `dist\site`.
Program nie jest podpisany, więc Windows może pokazać ostrzeżenie.

## Instalacja ze źródeł

1. Uruchom `install.bat` (raz). Tworzy środowisko `.venv` i skrót **iCableMirror** na pulpicie.
2. Podłącz iPhone'a i uruchom skrót albo `iCableMirror.bat`.

Po przeniesieniu folderu usuń `.venv` i uruchom `install.bat` ponownie.

## Sterowanie

Na pasku nad obrazem są przyciski: ekran główny, przełącznik aplikacji, dźwięk, kopiowanie tekstu, zrzut ekranu, blokada
telefonu, okno na wierzchu i pełny ekran. Wskaż przycisk, a zobaczysz opis i skrót.

| Akcja | Efekt |
|---|---|
| Lewy przycisk, przeciąganie | Dotyk, przesunięcie |
| Rolka | Przewijanie |
| Prawy przycisk, Alt+H | Ekran główny |
| Środkowy przycisk, Alt+S | Przełącznik aplikacji |
| Alt+P | Blokada |
| Alt+↑ / Alt+↓ / Alt+M | Głośniej / ciszej / wycisz |
| Alt+I | Siri |
| Alt+C | Pobierz skopiowany tekst z iPhone'a do schowka Windows |
| Alt+F, F11 | Pełny ekran |
| Alt+A | Dźwięk na komputerze: włącz, wyłącz |
| Alt+T | Okno zawsze na wierzchu |
| F12 | Zrzut ekranu do `Obrazy\iCableMirror` |
| Alt+Q | Zakończ |

Skróty używają lewego Alta. Prawy Alt trafia do iPhone'a, żeby działały polskie znaki. Na iPhonie musi być
ustawiona polska klawiatura.

Program pamięta rozmiar i położenie okna, dźwięk oraz tryb na wierzchu (`%LOCALAPPDATA%\iCableMirror\settings.json`).

## Schowek

Działa tylko w jedną stronę: z iPhone'a do Windows i tylko po naciśnięciu Alt+C. Skopiuj tekst na telefonie,
naciśnij Alt+C i wklej go na komputerze. Aplikacja nie wysyła schowka Windows do telefonu. Obrazy nie są
obsługiwane.

## Rozwiązywanie problemów

Gdy telefon nie jest widoczny, okno podaje przyczynę: brak Apple Devices, wyłączona usługa, brak sterownika albo
niepodłączony kabel. Enter otwiera wtedy Apple Devices lub jego stronę w sklepie. Program niczego sam nie instaluje.

Logi są w `%LOCALAPPDATA%\iCableMirror`: `app.log` (aplikacja), `mount.log` (przygotowanie), `stream.log` (strumień).

## Ograniczenia

- Brak połączenia przez Wi-Fi.
- Zamknij program, zanim odłączysz kabel. Inaczej iPhone może dalej pokazywać ikonę udostępniania ekranu;
  gasi ją ponowne podłączenie i zamknięcie programu albo restart telefonu.
- Przy nieruchomym ekranie telefon sam ogranicza liczbę klatek, w ruchu dochodzi do 60 fps.
- Aplikacja korzysta z nieoficjalnego dostępu do usług Apple. Aktualizacja iOS może wymagać nowszej wersji
  `pymobiledevice3`.

## Licencje

Program jest na licencji GPL-3.0, tak jak `pymobiledevice3`, z którego korzysta. Licencje wszystkich dołączonych bibliotek
są w pliku `THIRD-PARTY.txt` w paczce z programem.
