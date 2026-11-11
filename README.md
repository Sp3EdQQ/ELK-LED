<div align="center">

# ELK LED

**Jeden kolor dla taśmy LED i żarówek Wi-Fi — jednym kliknięciem.**

Aplikacja na Windows, która steruje taśmami LED **ELK-BLEDOM** przez Bluetooth
i żarówkami **Tuya / Smart Life** przez Wi-Fi z jednego miejsca, a także z widgetu na pulpicie.

![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![Bluetooth LE](https://img.shields.io/badge/Bluetooth-LE-0082FC?logo=bluetooth&logoColor=white)
![Tuya](https://img.shields.io/badge/Tuya-sterowanie%20lokalne-FF4800)
![Język](https://img.shields.io/badge/j%C4%99zyk-polski-DC143C)

<img src="docs/banner.png" alt="ELK LED – główne okno i widget na pulpicie" width="100%">

</div>

---

## Co potrafi

- 🎨 **Jeden kolor na wszystko**: kliknij *Niebieski*, a taśma i wszystkie żarówki świecą na niebiesko.
- 🏠 **Grupy świateł**, np. *Salon*, *Sypialnia*, *Biurko*: wybierasz grupę, potem kolor, a reszta zostaje bez zmian.
- 💡 **Prawdziwa biel**: żarówki przełączają się na białe diody (2700–6500 K), a taśma RGB miesza biel z kolorów.
- 🔆 **Włącznik i jasność** dla zaznaczonych świateł, a w zakładce *Urządzenia* włączanie każdego osobno.
- 📌 **Widget na pulpicie**: mały panel z kolorami, grupami i jasnością. Leży na pulpicie jak gadżet albo zawsze na wierzchu.
- 🖥️ **Działa w tle**: ikona przy zegarze i opcjonalny autostart z Windows (wtedy uruchamia się sam widget).
- ⏱️ **Wyłącznik czasowy** (15–120 min) i **harmonogram w sterowniku taśmy**, który działa nawet przy wyłączonym komputerze.
- 🔒 **Żarówki sterowane lokalnie**: klucze pobierasz raz kodem QR, a potem nic nie idzie przez chmurę.
- 🌗 Motyw **ciemny**, **jasny** lub **systemowy**.

## Zrzuty ekranu

### Kolor
Górny panel jest wspólny dla całej aplikacji: włącznik, jasność, świecący podgląd koloru oraz wybór
grup i świateł. Poniżej są kafelki kolorów, biel, własny kolor z koła i ulubione.

<img src="docs/screenshots/kolor.png" alt="Zakładka Kolor" width="100%">

### Grupy i urządzenia

<table>
  <tr>
    <td width="68%"><img src="docs/screenshots/urzadzenia.png" alt="Zakładka Urządzenia z grupami"></td>
    <td width="32%"><img src="docs/screenshots/grupa.png" alt="Edycja grupy"></td>
  </tr>
  <tr>
    <td>Grupy, stan połączenia i włączanie każdego światła osobno.</td>
    <td>Tworzenie grupy: nazwa i światła.</td>
  </tr>
</table>

### Widget na pulpicie

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/widget.png" alt="Widget – ciemny motyw" width="276"></td>
    <td align="center"><img src="docs/screenshots/widget-jasny.png" alt="Widget – jasny motyw" width="276"></td>
  </tr>
  <tr>
    <td align="center">Ciemny motyw</td>
    <td align="center">Jasny motyw</td>
  </tr>
</table>

### Timer i ustawienia

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/timer.png" alt="Zakładka Timer"></td>
    <td width="50%"><img src="docs/screenshots/ustawienia.png" alt="Zakładka Ustawienia"></td>
  </tr>
</table>

<details>
<summary><b>Jasny motyw</b></summary>
<br>
<img src="docs/screenshots/kolor-jasny.png" alt="Jasny motyw" width="100%">
</details>

## Instalacja

### Gotowy program (najprościej)

1. Pobierz **`ElkLED.exe`** z sekcji [**Releases**](../../releases). Nie potrzebujesz Pythona.
2. Uruchom. Windows SmartScreen może ostrzec przed nieznanym wydawcą: kliknij
   *Więcej informacji → Uruchom mimo to*.
3. Przy pierwszym wyszukiwaniu żarówek Windows zapyta o dostęp do sieci: zezwól na **sieci prywatne**.

### Z kodu źródłowego

```bash
git clone <adres-repozytorium>
cd led
start.bat
```

`start.bat` za pierwszym razem tworzy środowisko `.venv`, instaluje biblioteki z
`requirements.txt` i uruchamia aplikację bez okna konsoli. Ręcznie:

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\pythonw ElkLED.pyw
```

### Własny plik exe

```bash
build_exe.bat
```

Wynik trafi do `dist\ElkLED.exe` (jeden plik, PyInstaller).

## Pierwsze kroki

### 1. Taśma LED (Bluetooth)

Przy pierwszym uruchomieniu otworzy się wyszukiwanie. Kliknij **Połącz** przy swojej taśmie
(np. `ELK-BLEDOM07`). Aplikacja ją zapamięta i przy kolejnych startach połączy się sama.

> [!IMPORTANT]
> Sterownik taśmy przyjmuje **jedno połączenie naraz**. Jeśli taśma jest połączona z telefonem,
> komputer jej nie zobaczy, więc zamknij wtedy aplikację w telefonie.

### 2. Żarówki Wi-Fi (Smart Life / Tuya Smart)

Komputer steruje żarówkami bezpośrednio w sieci domowej, ale potrzebuje klucza każdej żarówki.
Klucze pobierasz **raz**:

1. **Urządzenia → Dodaj żarówki**.
2. W telefonie otwórz *Ja → Ustawienia → Konto i bezpieczeństwo → Kod użytkownika* i przepisz kod.
3. Kliknij **Pokaż kod QR** i zeskanuj go skanerem w tej samej aplikacji.

Klucze zapisują się tylko na tym komputerze (`%APPDATA%\ElkLED\config.json`).

> [!NOTE]
> Logowanie działa z kontami **Smart Life** i **Tuya Smart**. Aplikacje innych marek oparte na
> Tuya (np. **Setti+**) pokazują po zeskanowaniu komunikat o „przeznaczonej do tego aplikacji”.
> Żarówki trzeba wtedy przenieść do Smart Life:
> 1. Usuń żarówkę z aplikacji producenta albo zresetuj ją włącznikiem: wł.-wył.-wł.-wył.-wł.,
>    a gdy nie miga, o jedno przełączenie więcej.
> 2. W Smart Life: **+ → Dodaj urządzenie**, potem hasło do Wi-Fi 2,4 GHz.
> 3. W Google Home: **+ → Działa z Google → Smart Life**.

### 3. Grupy

**Urządzenia → Grupy → + Nowa grupa**: wpisz nazwę i zaznacz światła. Grupę wybierasz w górnym
panelu albo w widgecie. Samo zaznaczenie nie zmienia kolorów, robi to dopiero kliknięcie koloru.

### 4. Widget

Kliknij **Widget na pulpicie** w pasku bocznym. Widget przenosisz, przeciągając go za nagłówek.
W *Ustawieniach* możesz włączyć tryb **Zawsze na wierzchu** i **Uruchamiaj z Windows**.
Gdy widget jest włączony, krzyżyk okna tylko je chowa, a aplikacja działa dalej z ikoną przy zegarze.

## Jak to działa

<details>
<summary><b>Taśma ELK-BLEDOM – Bluetooth LE</b></summary>

Usługa `0xFFF0`, zapis bez potwierdzenia do charakterystyki `0xFFF3`. Każda komenda to 9 bajtów
w ramce `7E … EF`:

| Komenda | Ramka |
|---|---|
| Włącz | `7E 00 04 F0 00 01 FF 00 EF` |
| Wyłącz | `7E 00 04 00 00 00 FF 00 EF` |
| Kolor RGB | `7E 00 05 03 RR GG BB 00 EF` |
| Jasność 0–100 | `7E 00 01 JJ FF 00 FF 00 EF` |
| Ustaw zegar | `7E 00 83 HH MM SS DD 00 EF` |
| Harmonogram | `7E 00 82 HH MM 00 00/01 DNI EF` |

Różne partie sterowników mają nieco inne ramki. Aplikacja dobiera wariant automatycznie, a w razie
potrzeby można go zmienić w *Ustawieniach*. Komendy są kolejkowane według zasady „najnowsza
wygrywa”, więc przeciąganie po kole barw nie zapycha sterownika.
</details>

<details>
<summary><b>Żarówki Tuya – sterowanie lokalne</b></summary>

- **Klucze**: jednorazowe logowanie kodem QR (`tuya-device-sharing-sdk`, ta sama autoryzacja co
  w Home Assistant). Po pobraniu kluczy sesja w chmurze jest zamykana.
- **Sterowanie**: protokół Tuya 3.3–3.5 po TCP `6668` (`tinytuya`). Każda żarówka ma osobny wątek
  i trwałe połączenie.
- **Punkty danych (DP)**: `20` włącznik, `21` tryb (`white`/`colour`), `22` jasność, `23` temperatura bieli,
  `24` kolor HSV.
- **Wyszukiwanie IP**: rozgłoszenia UDP (`6666`/`6667`/`7000`), a gdy blokuje je zapora, skanowanie
  portu `6668` w sieci lokalnej i dopasowanie żarówki po kluczu.
</details>

<details>
<summary><b>Struktura kodu</b></summary>

```
ElkLED.pyw          punkt startowy (bez okna konsoli; --widget = sam widget)
elkled/
  gui.py            główne okno (customtkinter)
  widget.py         widget na pulpit
  system.py         ikona w zasobniku, autostart, jedna kopia programu
  theme.py          kolory, paleta świateł, ikony
  protocol.py       ramki BLE taśmy, warianty sterowników, konwersje kolorów
  ble.py            połączenie z taśmą (bleak), kolejka komend, autowznawianie
  tuya.py           żarówki: logowanie QR, sterowanie lokalne, wyszukiwanie IP
  graphics.py       ikony, koło barw, ikona aplikacji
  config.py         ustawienia w %APPDATA%\ElkLED\config.json
```
</details>

## Rozwiązywanie problemów

| Problem | Co zrobić |
|---|---|
| Taśma się łączy, ale nie zmienia koloru | *Ustawienia → Wariant protokołu*: wybierz inny wariant. |
| Nie widać taśmy w wyszukiwaniu | Rozłącz telefon, sprawdź Bluetooth w Windows i zasilanie taśmy. |
| Żarówka ma „brak połączenia” | *Urządzenia → Szukaj żarówek w sieci*. Jeśli w dzienniku jest „zły klucz”: *Pobierz klucze ponownie*. |
| Widget znika po Win+D | *Ustawienia → Zawsze na wierzchu*. |
| Program „już działa” | Kliknij ikonę przy zegarze albo uruchom program jeszcze raz, a otworzy się jego okno. |

## Podziękowania

- [dave-code-ruiz/elkbledom](https://github.com/dave-code-ruiz/elkbledom): opis protokołu ELK-BLEDOM
- [jasonacox/tinytuya](https://github.com/jasonacox/tinytuya): lokalny protokół Tuya
- [tuya/tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk): logowanie kodem QR
- [hbldh/bleak](https://github.com/hbldh/bleak): Bluetooth LE w Pythonie
- [TomSchimansky/CustomTkinter](https://github.com/TomSchimansky/CustomTkinter): interfejs
- [moses-palmer/pystray](https://github.com/moses-palmer/pystray): ikona w zasobniku

> Projekt niezależny, niezwiązany z producentami sterowników ELK, marką Setti+ ani firmą Tuya.
> Nazwy handlowe należą do ich właścicieli.
