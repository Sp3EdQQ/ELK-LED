# ELK LED

<a href="README.md"><img src="zrzuty/jezyk/pl.svg" alt="Polski" height="34"></a> <a href="README.en.md"><img src="zrzuty/jezyk/en-wybrany.svg" alt="English (selected)" height="34"></a>

![The program's window: power, brightness and light selection at the top, colour wheel and colour tiles below](zrzuty/okno.png)

## Contents

- [What it does](#what-it-does)
- [How to install](#how-to-install)
- [How to use](#how-to-use)
- [Help](#help)
- [Technology](#technology)

## What it does

Do you have an LED strip and colour bulbs, each with its own phone app? This program controls them together from your computer.

Click **Niebieski** (Blue) and the strip and every bulb turn blue. You can also put lights into a group, such as “Living room”, and change only that group. A small panel on the desktop lets you change the colour without opening the window.

The strip's app doesn't know about your bulbs, and the bulbs' app can't see the strip. Here everything is in one place, along with a sleep timer.

## How to install

1. Download **ElkLED.exe** from the [latest release](https://github.com/Sp3EdQQ/ELK-LED/releases/latest) and move it to where you want to keep it.
2. Run it. If Windows shows a warning, click **More info**, then **Run anyway**. It appears because the program has no paid signature.
3. When Windows asks about network access, allow **private networks**. Without it the program can't find the bulbs.

You need Windows 10 or 11. The strip must have an ELK-BLEDOM controller, and the computer needs Bluetooth. Bulbs must already be added in the Smart Life or Tuya Smart app. Just a strip or just bulbs is fine.

The program is in Polish. The button names below come with a translation.

## How to use

1. **Connect the strip.** On first start the program looks for it. Click **Połącz** (Connect) next to yours, for example `ELK-BLEDOM07`. Next time it connects by itself.
2. **Add the bulbs.** In the **Urządzenia** (Devices) tab click **Dodaj żarówki** (Add bulbs) and enter your user code. You'll find it on your phone: Me → Settings → Account and Security → User Code. Then click **Pokaż kod QR** (Show QR code) and scan it with the same app. You only do this once.
3. **Make a group.** Click **+ Nowa grupa** (New group), type a name and tick the lights.
4. **Turn on the panel.** Click **Widget na pulpicie** (Desktop widget). In **Ustawienia** (Settings) you can tick **Uruchamiaj z Windows (sam widget)** (Start with Windows, widget only).

From now on, pick a group and click a colour. While the panel is on, closing the window only hides it and the program stays next to the clock. In the **Timer** tab you can turn the lights off after a while and set the hours when the strip turns on and off, which work even with the computer off.

## Help

- **The strip doesn't show up:** close the strip's app on your phone, because the strip accepts only one connection at a time. Check Bluetooth and the power supply too.
- **The strip is connected but doesn't change colour:** in **Ustawienia** (Settings) choose another **Wariant protokołu** (Protocol variant).
- **A bulb has no connection:** in **Urządzenia** (Devices) click **Szukaj żarówek w sieci** (Look for bulbs on the network). If the log says “zły klucz” (wrong key), click **Pobierz klucze ponownie** (Download the keys again).
- **The QR code doesn't work in another brand's app, such as Setti+:** the bulb has to move to Smart Life. Remove it from the old app or reset it with the switch (on-off-on-off-on, and once more if it doesn't blink), then in Smart Life choose + → Add Device and enter your 2.4 GHz Wi-Fi password. If you control it through Google Home, link Smart Life there.
- **The panel disappears after Win+D:** in **Ustawienia** turn on **Zawsze na wierzchu** (Always on top).
- **The program is “already running”:** start it once more and its window opens.
- **Something else:** [describe the problem](https://github.com/Sp3EdQQ/ELK-LED/issues).
- **Updating:** right-click the icon next to the clock, choose **Zakończ** (Quit) and replace the exe file. Your settings stay.
- **Removing:** turn off **Uruchamiaj z Windows**, choose **Zakończ**, then delete the exe file and the `%APPDATA%\ElkLED` folder. That folder also holds the bulbs' keys.

## Technology

The program is written in Python, with a CustomTkinter window. It talks to the strip over Bluetooth LE (`bleak`) and to the bulbs over your home network (`tinytuya`). It connects to the internet only once, to download the bulbs' keys.

### Bulbs without the cloud

Programs for smart bulbs often control them through the maker's server. Without internet you then can't even change the colour of your desk lamp.

This program signs in with a QR code (`tuya-device-sharing-sdk`), downloads the keys and closes the session. The keys are saved only on your computer. After that it connects to each bulb directly, using the Tuya 3.3–3.5 protocol on TCP port 6668.

| | Through the cloud | This program |
|---|---|---|
| Without internet | doesn't work | works |
| Path of a command | through the maker's server | inside your home network |
| Signing in | permanent | once, for the keys |

It finds bulbs through UDP broadcasts (6666, 6667, 7000). If a firewall blocks them, it checks port 6668 on the local network and matches each bulb by its key. Every bulb has its own thread and a lasting connection. Data points used: `20` power, `21` mode, `22` brightness, `23` white temperature, `24` HSV colour.

### A strip that keeps up with the mouse

Dragging across the colour wheel produces dozens of colours a second. The strip's controller would run through them one by one and fall behind. Here the newest command replaces those still waiting, so the strip shows the current colour.

Controllers from different batches use slightly different commands, so the program picks the variant itself. It writes to characteristic `0xFFF3` in service `0xFFF0`, 9 bytes at a time:

| Command | Frame |
|---|---|
| On | `7E 00 04 F0 00 01 FF 00 EF` |
| Off | `7E 00 04 00 00 00 FF 00 EF` |
| RGB colour | `7E 00 05 03 RR GG BB 00 EF` |
| Brightness 0–100 | `7E 00 01 JJ FF 00 FF 00 EF` |
| Set the clock | `7E 00 83 HH MM SS DD 00 EF` |
| Schedule | `7E 00 82 HH MM 00 00/01 DAYS EF` |

### Building from source

You need [Python 3](https://www.python.org/downloads/). `start.bat` installs the libraries into a `.venv` folder and starts the program. To build the exe:

```powershell
.\build_exe.bat
```

The finished file appears in `dist\ElkLED.exe`. The code is in the `elkled` folder: `gui.py` is the window, `widget.py` the panel, `ble.py` and `protocol.py` the strip, and `tuya.py` the bulbs.

### Thanks

- [elkbledom](https://github.com/dave-code-ruiz/elkbledom): description of the strip's protocol
- [tinytuya](https://github.com/jasonacox/tinytuya) and [tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk): bulbs
- [bleak](https://github.com/hbldh/bleak): Bluetooth LE
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) and [pystray](https://github.com/moses-palmer/pystray): window and tray icon

This is an independent project, not affiliated with the makers of ELK controllers, the Setti+ brand or Tuya. Trade names belong to their owners.
