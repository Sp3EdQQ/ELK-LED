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

Masz taśmę LED i kolorowe żarówki, a każdą z nich ustawiasz w innej aplikacji na telefonie? Ten program steruje nimi razem: z komputera i z telefonu.

Klikasz **Niebieski** i taśma oraz wszystkie żarówki świecą na niebiesko. Możesz też połączyć światła w grupę, na przykład „Salon”, i zmieniać tylko ją. Na komputerze mały panel na pulpicie pozwala zmienić kolor bez otwierania okna.

Aplikacja od taśmy nie zna Twoich żarówek, a aplikacja od żarówek nie widzi taśmy. Tutaj wszystko jest w jednym miejscu, razem z godzinami włączania i wyłączania taśmy.

## Jak zainstalować

Taśma musi mieć sterownik ELK-BLEDOM. Żarówki muszą być dodane w aplikacji Smart Life albo Tuya Smart. Wystarczy sama taśma albo same żarówki.

### Na komputerze

1. Pobierz **ElkLED.exe** z [najnowszego wydania](https://github.com/Sp3EdQQ/ELK-LED/releases/latest) i przenieś go tam, gdzie ma zostać.
2. Uruchom go. Jeśli Windows pokaże ostrzeżenie, kliknij **Więcej informacji**, a potem **Uruchom mimo to**. Pojawia się, bo program nie ma płatnego podpisu.
3. Gdy Windows zapyta o dostęp do sieci, zezwól na **sieci prywatne**. Bez tego program nie znajdzie żarówek.

Potrzebny jest Windows 10 lub 11, a do taśmy także Bluetooth w komputerze.

### Na telefonie

1. Otwórz na telefonie [wydanie na Androida](https://github.com/Sp3EdQQ/ELK-LED/releases/tag/android-v1.0.0) i pobierz **ElkLED.apk**.
2. Otwórz pobrany plik. Jeśli Android zapyta, zezwól przeglądarce na instalowanie aplikacji. Pyta, bo aplikacja nie pochodzi ze Sklepu Play.
3. Potwierdź instalację.

Potrzebny jest Android 8 lub nowszy. Taśmę połączysz od razu w telefonie. Żarówki przeniesiesz z programu na komputerze, bo to on pobiera ich klucze.

## Jak używać

### Na komputerze

1. **Połącz taśmę.** Przy pierwszym uruchomieniu program sam jej szuka. Kliknij **Połącz** przy swojej, na przykład `ELK-BLEDOM07`. Następnym razem połączy się sama.
2. **Dodaj żarówki.** W zakładce **Urządzenia** kliknij **Dodaj żarówki** i wpisz kod użytkownika. Znajdziesz go w telefonie: Ja → Ustawienia → Konto i bezpieczeństwo → Kod użytkownika. Potem kliknij **Pokaż kod QR** i zeskanuj go tą samą aplikacją. Robisz to tylko raz.
3. **Zrób grupę.** Kliknij **+ Nowa grupa**, wpisz nazwę i zaznacz światła.
4. **Włącz panel.** Kliknij **Widget na pulpicie**. W zakładce **Ustawienia** możesz zaznaczyć **Uruchamiaj z Windows (sam widget)**.

Od teraz wybierasz grupę i klikasz kolor. Gdy panel jest włączony, zamknięcie okna tylko je chowa, a program zostaje przy zegarze. W zakładce **Timer** ustawisz wyłączenie świateł po czasie oraz godziny włączania i wyłączania taśmy, które działają nawet przy wyłączonym komputerze.

### Na telefonie

1. **Przenieś światła z komputera.** W programie na komputerze wejdź w **Ustawienia** i kliknij **Pokaż kod dla telefonu**. W telefonie wejdź w **Urządzenia** i dotknij **Skanuj kod z komputera**. Przeniosą się żarówki, taśma, grupy i ulubione kolory.
2. **Połącz taśmę.** Jeśli masz samą taśmę, zamiast skanować kod dotknij **Szukaj taśmy** i wybierz swoją. Najpierw kliknij **Rozłącz** w programie na komputerze.
3. **Zmień kolor.** W zakładce **Kolor** zaznacz światła albo grupę i dotknij koloru.

Telefon musi być w tej samej sieci Wi-Fi co żarówki. Gdy wychodzisz z aplikacji, zwalnia ona taśmę, żeby mógł się z nią połączyć komputer. W zakładce **Timer** ustawisz godziny włączania i wyłączania taśmy. Wyłącznika czasowego i panelu na telefonie nie ma.

## Pomoc

- **Nie widać taśmy:** taśma przyjmuje tylko jedno połączenie naraz. Zamknij jej aplikację w telefonie i kliknij **Rozłącz** w programie na komputerze. Sprawdź też Bluetooth i zasilanie.
- **Taśma jest połączona, ale nie zmienia koloru:** wybierz inny **Wariant protokołu**. Na komputerze jest w **Ustawieniach**, a na telefonie w **Urządzeniach**.
- **Żarówka nie ma połączenia:** w **Urządzeniach** kliknij **Szukaj żarówek w sieci**. Jeśli dziennik pokazuje „zły klucz”, kliknij **Pobierz klucze ponownie**.
- **Żarówki działają na komputerze, a na telefonie nie:** połącz telefon z tym samym Wi-Fi i w **Urządzeniach** dotknij **Szukaj w sieci**. Po ponownym pobraniu kluczy na komputerze zeskanuj kod jeszcze raz.
- **Kod QR nie działa w aplikacji innej marki, np. Setti+:** żarówkę trzeba przenieść do Smart Life. Usuń ją ze starej aplikacji albo zresetuj włącznikiem (wł.-wył.-wł.-wył.-wł., a gdy nie miga, jeszcze raz), a potem w Smart Life wybierz + → Dodaj urządzenie i podaj hasło do Wi-Fi 2,4 GHz. Jeśli sterujesz nią przez Google Home, połącz w nim Smart Life.
- **Panel znika po Win+D:** w **Ustawieniach** włącz **Zawsze na wierzchu**.
- **Program „już działa”:** uruchom go jeszcze raz, a otworzy się jego okno.
- **Coś innego:** [opisz problem](https://github.com/Sp3EdQQ/ELK-LED/issues).
- **Aktualizacja na komputerze:** kliknij ikonę przy zegarze prawym przyciskiem, wybierz **Zakończ** i podmień plik exe. Ustawienia zostają.
- **Aktualizacja na telefonie:** pobierz nowy plik apk i otwórz go. Ustawienia zostają.
- **Usuwanie z komputera:** wyłącz **Uruchamiaj z Windows**, wybierz **Zakończ**, usuń plik exe i folder `%APPDATA%\ElkLED`. W tym folderze są też klucze żarówek.
- **Usuwanie z telefonu:** odinstaluj aplikację. Klucze żarówek znikną razem z nią.

## Technologia

Program na Windows jest napisany w Pythonie, z oknem w CustomTkinter. Z taśmą rozmawia przez Bluetooth LE (`bleak`), a z żarówkami w sieci domowej (`tinytuya`). Z internetem łączy się tylko raz, przy pobieraniu kluczy żarówek. Aplikacja na Androida to Kotlin i Jetpack Compose. Protokoły taśmy i żarówek ma napisane od nowa, a z internetem nie łączy się wcale.

### Żarówki bez chmury

Programy do żarówek często sterują nimi przez serwer producenta. Wtedy bez internetu nie zmienisz nawet koloru lampki na biurku.

Ten program loguje się kodem QR (`tuya-device-sharing-sdk`), pobiera klucze i zamyka sesję. Klucze zapisuje na komputerze, a na telefon trafiają tylko przez kod QR pokazany na ekranie. Potem łączy się z każdą żarówką bezpośrednio, protokołem Tuya 3.3–3.5 na porcie TCP 6668.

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

### Dwa programy, te same polecenia

Dwie osobne wersje łatwo się rozjeżdżają: ten sam kolor świeci inaczej na telefonie i na komputerze. Dlatego przy każdej zmianie GitHub liczy ramki i kolory programem na Windows i porównuje z nimi aplikację na Androida. Potem uruchamia ją w emulatorze i sprawdza, co dotarło do udawanych żarówek w wersjach 3.3, 3.4 i 3.5.

### Budowanie ze źródeł

Do programu na Windows potrzebny jest [Python 3](https://www.python.org/downloads/). `start.bat` instaluje biblioteki do folderu `.venv` i uruchamia program. Plik exe zbudujesz tak:

```powershell
.\build_exe.bat
```

Gotowy plik pojawi się w `dist\ElkLED.exe`. Aplikacja na Androida wymaga JDK 17 i Android SDK 36. W folderze `android` uruchom:

```powershell
.\gradlew.bat assembleRelease
```

APK pojawi się w `android\app\build\outputs\apk\release`, podpisany kluczem testowym. Kod programu na Windows jest w folderze `elkled`: `gui.py` to okno, `widget.py` panel, `ble.py` i `protocol.py` taśma, a `tuya.py` żarówki. Kod aplikacji na Androida jest w folderze `android`.

### Podziękowania

- [elkbledom](https://github.com/dave-code-ruiz/elkbledom): opis protokołu taśmy
- [tinytuya](https://github.com/jasonacox/tinytuya) i [tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk): żarówki
- [bleak](https://github.com/hbldh/bleak): Bluetooth LE
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) i [pystray](https://github.com/moses-palmer/pystray): okno i ikona przy zegarze
- [ZXing Android Embedded](https://github.com/journeyapps/zxing-android-embedded): skaner kodów w telefonie

Projekt jest niezależny i niezwiązany z producentami sterowników ELK, marką Setti+ ani firmą Tuya. Nazwy handlowe należą do ich właścicieli.
