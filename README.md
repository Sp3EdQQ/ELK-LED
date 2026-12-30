# ELK LED

<a href="README.md"><img src="zrzuty/jezyk/pl-wybrany.svg" alt="Polski (wybrany)" height="34"></a> <a href="README.en.md"><img src="zrzuty/jezyk/en.svg" alt="English" height="34"></a>

![Okno programu: włącznik, jasność i wybór świateł u góry, koło barw i kafelki kolorów poniżej](zrzuty/okno.png)

## Spis treści

- [Co robi ten program](#co-robi-ten-program)
- [Jak zainstalować](#jak-zainstalować)
- [Jak używać](#jak-używać)
- [Pomoc](#pomoc)
- [Technologia](#technologia)

## Co robi ten program

Masz taśmę LED i kolorowe żarówki, a każdą z nich ustawiasz w innej aplikacji na telefonie? Ten program steruje nimi razem z komputera.

Klikasz **Niebieski** i taśma oraz wszystkie żarówki świecą na niebiesko. Możesz też połączyć światła w grupę, na przykład „Salon”, i zmieniać tylko ją. Mały panel na pulpicie pozwala zmienić kolor bez otwierania okna.

Aplikacja od taśmy nie zna Twoich żarówek, a aplikacja od żarówek nie widzi taśmy. Tutaj wszystko jest w jednym miejscu, razem z wyłącznikiem czasowym.

## Jak zainstalować

1. Pobierz **ElkLED.exe** z [najnowszego wydania](https://github.com/Sp3EdQQ/ELK-LED/releases/latest) i przenieś go tam, gdzie ma zostać.
2. Uruchom go. Jeśli Windows pokaże ostrzeżenie, kliknij **Więcej informacji**, a potem **Uruchom mimo to**. Pojawia się, bo program nie ma płatnego podpisu.
3. Gdy Windows zapyta o dostęp do sieci, zezwól na **sieci prywatne**. Bez tego program nie znajdzie żarówek.

Potrzebny jest Windows 10 lub 11. Taśma musi mieć sterownik ELK-BLEDOM, a komputer Bluetooth. Żarówki muszą być dodane w aplikacji Smart Life albo Tuya Smart. Wystarczy sama taśma albo same żarówki.

## Jak używać

1. **Połącz taśmę.** Przy pierwszym uruchomieniu program sam jej szuka. Kliknij **Połącz** przy swojej, na przykład `ELK-BLEDOM07`. Następnym razem połączy się sama.
2. **Dodaj żarówki.** W zakładce **Urządzenia** kliknij **Dodaj żarówki** i wpisz kod użytkownika. Znajdziesz go w telefonie: Ja → Ustawienia → Konto i bezpieczeństwo → Kod użytkownika. Potem kliknij **Pokaż kod QR** i zeskanuj go tą samą aplikacją. Robisz to tylko raz.
3. **Zrób grupę.** Kliknij **+ Nowa grupa**, wpisz nazwę i zaznacz światła.
4. **Włącz panel.** Kliknij **Widget na pulpicie**. W zakładce **Ustawienia** możesz zaznaczyć **Uruchamiaj z Windows (sam widget)**.

Od teraz wybierasz grupę i klikasz kolor. Gdy panel jest włączony, zamknięcie okna tylko je chowa, a program zostaje przy zegarze. W zakładce **Timer** ustawisz wyłączenie świateł po czasie oraz godziny włączania i wyłączania taśmy, które działają nawet przy wyłączonym komputerze.

## Pomoc

- **Nie widać taśmy:** zamknij aplikację taśmy w telefonie, bo taśma przyjmuje tylko jedno połączenie naraz. Sprawdź też Bluetooth i zasilanie.
- **Taśma jest połączona, ale nie zmienia koloru:** w **Ustawieniach** wybierz inny **Wariant protokołu**.
- **Żarówka nie ma połączenia:** w **Urządzeniach** kliknij **Szukaj żarówek w sieci**. Jeśli dziennik pokazuje „zły klucz”, kliknij **Pobierz klucze ponownie**.
- **Kod QR nie działa w aplikacji innej marki, np. Setti+:** żarówkę trzeba przenieść do Smart Life. Usuń ją ze starej aplikacji albo zresetuj włącznikiem (wł.-wył.-wł.-wył.-wł., a gdy nie miga, jeszcze raz), a potem w Smart Life wybierz + → Dodaj urządzenie i podaj hasło do Wi-Fi 2,4 GHz. Jeśli sterujesz nią przez Google Home, połącz w nim Smart Life.
- **Panel znika po Win+D:** w **Ustawieniach** włącz **Zawsze na wierzchu**.
- **Program „już działa”:** uruchom go jeszcze raz, a otworzy się jego okno.
- **Coś innego:** [opisz problem](https://github.com/Sp3EdQQ/ELK-LED/issues).
- **Aktualizacja:** kliknij ikonę przy zegarze prawym przyciskiem, wybierz **Zakończ** i podmień plik exe. Ustawienia zostają.
- **Usuwanie:** wyłącz **Uruchamiaj z Windows**, wybierz **Zakończ**, usuń plik exe i folder `%APPDATA%\ElkLED`. W tym folderze są też klucze żarówek.

## Technologia

Program jest napisany w Pythonie, z oknem w CustomTkinter. Z taśmą rozmawia przez Bluetooth LE (`bleak`), a z żarówkami w sieci domowej (`tinytuya`). Z internetem łączy się tylko raz, przy pobieraniu kluczy żarówek.

### Żarówki bez chmury

Programy do żarówek często sterują nimi przez serwer producenta. Wtedy bez internetu nie zmienisz nawet koloru lampki na biurku.

Ten program loguje się kodem QR (`tuya-device-sharing-sdk`), pobiera klucze i zamyka sesję. Klucze zapisuje tylko na komputerze. Potem łączy się z każdą żarówką bezpośrednio, protokołem Tuya 3.3–3.5 na porcie TCP 6668.

| | Przez chmurę | Ten program |
|---|---|---|
| Bez internetu | nie działa | działa |
| Droga polecenia | przez serwer producenta | w sieci domowej |
| Logowanie | stałe | raz, po klucze |

Żarówki szuka przez rozgłoszenia UDP (6666, 6667, 7000). Gdy blokuje je zapora, sprawdza port 6668 w sieci lokalnej i dopasowuje żarówkę po kluczu. Każda żarówka ma osobny wątek i stałe połączenie. Używane punkty danych: `20` włącznik, `21` tryb, `22` jasność, `23` temperatura bieli, `24` kolor HSV.

### Taśma, która nadąża za myszą

Przeciąganie po kole barw daje dziesiątki kolorów na sekundę. Sterownik taśmy wykonywałby je po kolei i zostawał w tyle. Tutaj najnowsze polecenie zastępuje te, które jeszcze czekają, więc taśma pokazuje aktualny kolor.

Sterowniki z różnych partii różnią się poleceniami, dlatego program sam dobiera wariant. Zapisuje do charakterystyki `0xFFF3` w usłudze `0xFFF0`, po 9 bajtów:

| Polecenie | Ramka |
|---|---|
| Włącz | `7E 00 04 F0 00 01 FF 00 EF` |
| Wyłącz | `7E 00 04 00 00 00 FF 00 EF` |
| Kolor RGB | `7E 00 05 03 RR GG BB 00 EF` |
| Jasność 0–100 | `7E 00 01 JJ FF 00 FF 00 EF` |
| Ustaw zegar | `7E 00 83 HH MM SS DD 00 EF` |
| Harmonogram | `7E 00 82 HH MM 00 00/01 DNI EF` |

### Budowanie ze źródeł

Potrzebny jest [Python 3](https://www.python.org/downloads/). `start.bat` instaluje biblioteki do folderu `.venv` i uruchamia program. Plik exe zbudujesz tak:

```powershell
.\build_exe.bat
```

Gotowy plik pojawi się w `dist\ElkLED.exe`. Kod jest w folderze `elkled`: `gui.py` to okno, `widget.py` panel, `ble.py` i `protocol.py` taśma, a `tuya.py` żarówki.

### Podziękowania

- [elkbledom](https://github.com/dave-code-ruiz/elkbledom): opis protokołu taśmy
- [tinytuya](https://github.com/jasonacox/tinytuya) i [tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk): żarówki
- [bleak](https://github.com/hbldh/bleak): Bluetooth LE
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) i [pystray](https://github.com/moses-palmer/pystray): okno i ikona przy zegarze

Projekt jest niezależny i niezwiązany z producentami sterowników ELK, marką Setti+ ani firmą Tuya. Nazwy handlowe należą do ich właścicieli.
