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

Do you have an LED strip and colour bulbs, each with its own phone app? This program controls them together, from your computer and from your phone.

Click **Niebieski** (Blue) and the strip and every bulb turn blue. You can also put lights into a group, such as “Living room”, and change only that group. On the computer, a small panel on the desktop lets you change the colour without opening the window.

The strip's app doesn't know about your bulbs, and the bulbs' app can't see the strip. Here everything is in one place, along with the hours when the strip turns on and off.

## How to install

The strip must have an ELK-BLEDOM controller. Bulbs must already be added in the Smart Life or Tuya Smart app. Just a strip or just bulbs is fine.

Both programs are in Polish. The button names below come with a translation.

### On the computer

1. Download **ElkLED.exe** from the [latest release](https://github.com/Sp3EdQQ/ELK-LED/releases/latest) and move it to where you want to keep it.
2. Run it. If Windows shows a warning, click **More info**, then **Run anyway**. It appears because the program has no paid signature.
3. When Windows asks about network access, allow **private networks**. Without it the program can't find the bulbs.

You need Windows 10 or 11, and Bluetooth in the computer if you have a strip.

### On the phone

1. On your phone, open the [Android release](https://github.com/Sp3EdQQ/ELK-LED/releases/tag/android-v1.0.0) and download **ElkLED.apk**.
2. Open the downloaded file. If Android asks, allow your browser to install apps. It asks because the app doesn't come from the Play Store.
3. Confirm the installation.

You need Android 8 or newer. The strip connects straight from the phone. Bulbs are moved over from the program on the computer, because that is what downloads their keys.

## How to use

### On the computer

1. **Connect the strip.** On first start the program looks for it. Click **Połącz** (Connect) next to yours, for example `ELK-BLEDOM07`. Next time it connects by itself.
2. **Add the bulbs.** In the **Urządzenia** (Devices) tab click **Dodaj żarówki** (Add bulbs) and enter your user code. You'll find it on your phone: Me → Settings → Account and Security → User Code. Then click **Pokaż kod QR** (Show QR code) and scan it with the same app. You only do this once.
3. **Make a group.** Click **+ Nowa grupa** (New group), type a name and tick the lights.
4. **Turn on the panel.** Click **Widget na pulpicie** (Desktop widget). In **Ustawienia** (Settings) you can tick **Uruchamiaj z Windows (sam widget)** (Start with Windows, widget only).

From now on, pick a group and click a colour. While the panel is on, closing the window only hides it and the program stays next to the clock. In the **Timer** tab you can turn the lights off after a while and set the hours when the strip turns on and off, which work even with the computer off.

### On the phone

1. **Move the lights from the computer.** In the program on the computer open **Ustawienia** (Settings) and click **Pokaż kod dla telefonu** (Show the code for the phone). On the phone open **Urządzenia** (Devices) and tap **Skanuj kod z komputera** (Scan the code from the computer). Bulbs, the strip, groups and favourite colours move over.
2. **Connect the strip.** If you only have a strip, skip the code, tap **Szukaj taśmy** (Look for the strip) and pick yours. First click **Rozłącz** (Disconnect) in the program on the computer.
3. **Change the colour.** In the **Kolor** (Colour) tab select lights or a group and tap a colour.

The phone must be on the same Wi-Fi network as the bulbs. When you leave the app it lets go of the strip, so the computer can connect to it. In the **Timer** tab you set the hours when the strip turns on and off. The phone app has no sleep timer and no panel.

## Help

- **The strip doesn't show up:** the strip accepts only one connection at a time. Close its own app on your phone and click **Rozłącz** (Disconnect) in the program on the computer. Check Bluetooth and the power supply too.
- **The strip is connected but doesn't change colour:** choose another **Wariant protokołu** (Protocol variant). On the computer it is in **Ustawienia** (Settings), on the phone in **Urządzenia** (Devices).
- **A bulb has no connection:** in **Urządzenia** (Devices) click **Szukaj żarówek w sieci** (Look for bulbs on the network). If the log says “zły klucz” (wrong key), click **Pobierz klucze ponownie** (Download the keys again).
- **Bulbs work on the computer but not on the phone:** connect the phone to the same Wi-Fi and in **Urządzenia** tap **Szukaj w sieci** (Look on the network). After downloading the keys again on the computer, scan the code once more.
- **The QR code doesn't work in another brand's app, such as Setti+:** the bulb has to move to Smart Life. Remove it from the old app or reset it with the switch (on-off-on-off-on, and once more if it doesn't blink), then in Smart Life choose + → Add Device and enter your 2.4 GHz Wi-Fi password. If you control it through Google Home, link Smart Life there.
- **The panel disappears after Win+D:** in **Ustawienia** turn on **Zawsze na wierzchu** (Always on top).
- **The program is “already running”:** start it once more and its window opens.
- **Something else:** [describe the problem](https://github.com/Sp3EdQQ/ELK-LED/issues).
- **Updating on the computer:** right-click the icon next to the clock, choose **Zakończ** (Quit) and replace the exe file. Your settings stay.
- **Updating on the phone:** download the new apk file and open it. Your settings stay.
- **Removing from the computer:** turn off **Uruchamiaj z Windows**, choose **Zakończ**, then delete the exe file and the `%APPDATA%\ElkLED` folder. That folder also holds the bulbs' keys.
- **Removing from the phone:** uninstall the app. The bulbs' keys go with it.

## Technology

The Windows program is written in Python, with a CustomTkinter window. It talks to the strip over Bluetooth LE (`bleak`) and to the bulbs over your home network (`tinytuya`). It connects to the internet only once, to download the bulbs' keys. The Android app is Kotlin and Jetpack Compose. It has its own implementation of the strip's and the bulbs' protocols and never connects to the internet.

### Bulbs without the cloud

Programs for smart bulbs often control them through the maker's server. Without internet you then can't even change the colour of your desk lamp.

This program signs in with a QR code (`tuya-device-sharing-sdk`), downloads the keys and closes the session. The keys are saved on your computer and reach the phone only through the QR code shown on the screen. After that it connects to each bulb directly, using the Tuya 3.3–3.5 protocol on TCP port 6668.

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

### Two programs, the same commands

Two separate versions easily drift apart: the same colour looks different from the phone and from the computer. So on every change GitHub calculates frames and colours with the Windows program and compares the Android app with them. Then it runs the app in an emulator and checks what reached simulated bulbs using versions 3.3, 3.4 and 3.5.

### Building from source

For the Windows program you need [Python 3](https://www.python.org/downloads/). `start.bat` installs the libraries into a `.venv` folder and starts the program. To build the exe:

```powershell
.\build_exe.bat
```

The finished file appears in `dist\ElkLED.exe`. The Android app needs JDK 17 and Android SDK 36. In the `android` folder run:

```powershell
.\gradlew.bat assembleRelease
```

The APK appears in `android\app\build\outputs\apk\release`, signed with a test key. The Windows program's code is in the `elkled` folder: `gui.py` is the window, `widget.py` the panel, `ble.py` and `protocol.py` the strip, and `tuya.py` the bulbs. The Android app's code is in the `android` folder.

### Thanks

- [elkbledom](https://github.com/dave-code-ruiz/elkbledom): description of the strip's protocol
- [tinytuya](https://github.com/jasonacox/tinytuya) and [tuya-device-sharing-sdk](https://github.com/tuya/tuya-device-sharing-sdk): bulbs
- [bleak](https://github.com/hbldh/bleak): Bluetooth LE
- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) and [pystray](https://github.com/moses-palmer/pystray): window and tray icon
- [ZXing Android Embedded](https://github.com/journeyapps/zxing-android-embedded): code scanner on the phone

This is an independent project, not affiliated with the makers of ELK controllers, the Setti+ brand or Tuya. Trade names belong to their owners.
