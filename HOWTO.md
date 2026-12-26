# Bible Verse Clock — How to Build One

The Bible Verse Clock is a Raspberry Pi that shows the time as a Bible
reference: the hour picks the chapter, the minute picks the verse, and a
matching verse is displayed under the reference. At 10:31 it might show
"Proverbs 10:31" with the verse text below it. The verse changes every
minute, and by default the translation changes with it.

This guide takes you from bare parts to a finished, framed clock.

## Parts

- Raspberry Pi 4 or 5 (2 GB or more is plenty)
- Official 5 V power supply for that Pi (USB-C on the Pi 4/5) — do not
  run a Pi through a bargain supply or an inline switch cable; low
  voltage corrupts SD cards
- microSD card, 8 GB or larger (16–32 GB recommended)
- Elecrow 5 inch 800x480 HDMI touchscreen (the display the development
  unit uses), or another HDMI display. Touch is optional, but the
  clock's on-screen corner buttons need it
- HDMI cable to suit the Pi (micro-HDMI on a Pi 4/5)
- USB cable between the Pi and the display (carries touch, and power
  on the Elecrow)
- A case or frame to suit the display — a 3D printed case or a simple
  wood frame both work
- Optional: a 90 degree USB adapter so the display's power cord exits
  the back of the frame instead of the top

You also need a computer (Windows, Mac or Linux) to write the SD card,
and — for the first setup only — a USB keyboard and mouse for the Pi
are handy, though everything after Step 2 can be done over SSH or VNC.

## Step 1 — Write the operating system to the SD card

1. Install Raspberry Pi Imager on your computer:
   https://www.raspberrypi.com/software/
2. Put the microSD card in the computer, open Imager, and choose the
   latest **Raspberry Pi OS (desktop)** image.
3. When Imager offers OS customisation, say yes and set:
   - Hostname: `bibleclock`
   - Username: `pi`, and a password of your choosing
   - Your Wi-Fi network name and password
   - Locale / time zone
   - Enable SSH (under Services)
4. Write the card, put it in the Pi, connect the display (Step 3 can be
   done now or after the first boot), and power the Pi up. The first
   boot takes a while — let it finish and reboot itself if it wants to.

## Step 2 — Update the OS

Open a terminal on the Pi (or SSH in) and run:

```
sudo apt update
sudo apt full-upgrade
sudo reboot
```

## Step 3 — Connect the display

For the Elecrow 5 inch HDMI display, no driver is needed on current
Raspberry Pi OS:

- HDMI cable: Pi to the display (picture)
- USB cable: Pi to the display (touch, and power on this model)

If the picture is upside down for your frame, fix it on the desktop:
Preferences → Screen Configuration, right-click the HDMI screen,
Orientation → Inverted.

Note: the older GPIO-ribbon version of this display family is a
different animal — see `touchscreen 5inch instructions.txt` in this
repo if you have that one.

## Step 4 — Install the extras

One line installs everything the clock needs beyond the stock OS:

```
sudo apt install -y git python3-requests comitup brightnessctl ddcutil
```

- `python3-requests` — fetches verses from the online Bible API
- `comitup` — rehoming: if the Pi ever finds itself on a network it
  doesn't know, it puts up its own setup access point and web page so
  you can join it to the new Wi-Fi without a keyboard, monitor or
  reflash (see "Moving the clock to a new network" below)
- `brightnessctl` and `ddcutil` — give the clock ways to dim the panel
  on schedule; it tries each in turn and uses the first that answers

## Step 5 — Get the software

Clone the repo as the normal user (do **not** use sudo here — the
clock updates itself later as this user, and root-owned files break
that):

```
cd ~
git clone https://github.com/markyharris/bible_clock.git
cd bible_clock
```

## Step 6 — Test run

```
python3 bible_clock.py
```

The clock should open full screen, showing the current time as a book,
chapter and verse, with the verse text beneath it. It re-picks the
verse on each minute. Press Ctrl+C in the terminal to stop it, or use
the Quit corner button described below.

If it opens in a small window instead of full screen on this first
run, don't worry — the autostart setup in the next step is where the
boot-time race used to bite, and the program now sizes itself to the
screen and re-asserts full screen during its first seconds.

## Step 7 — Start it at boot

Follow `autostart_instructions.txt` in this repo: it creates a
`.desktop` launcher in `/home/pi/.config/autostart` that runs

```
/usr/bin/python3 /home/pi/bible_clock/bible_clock.py
```

The same file shows how to add a desktop shortcut using the provided
`bible_icon.png`. Reboot and confirm the clock comes up on its own:

```
sudo reboot
```

## Step 8 — Find the admin page

The clock runs a web admin page on port 5000. For the first ~45
seconds after startup it shows its own admin address at the bottom of
the screen, for example:

```
Admin: http://192.168.87.45:5000
```

If you set the hostname in Step 1, `http://bibleclock.local:5000`
also works from any computer on the same network. There is no login —
the page is meant for your home network only.

The admin page is also how the **Project Finder** tool recognises the
clock: it answers `/api/status` with a JSON identity
(`"device": "bible-clock"`), so a network scan lists it with a link
straight to its admin page even if DHCP has moved it.

## Step 9 — Set it up from the admin page

The admin page is organised in sections:

- **Theme** — five presets: Classic, Parchment, Midnight, Slate,
  Burgundy & Gold. A theme loads its colors and fonts into the
  ordinary settings; tweak anything afterwards by hand and the theme
  reads "Custom".
- **Display** — 12/24 hour format and related display options.
- **Colors** — the light-mode and dark-mode colors, each with sliders
  and live readouts.
- **Light / Dark Schedule** — when dark mode starts in the evening
  (default 21:00) and light mode returns in the morning (default
  07:30). You can also flip modes manually, or turn the schedule off.
- **Brightness** — Day brightness (default 100%) and Night brightness
  (default 35%). The night level is applied whenever dark mode is on,
  on schedule or flipped by hand. If your panel answers to none of the
  control methods, the section says so and the sliders simply have no
  effect on that display.
- **Verses** — Verse source: *Auto* (online API, falling back to the
  bundled offline ASV when a fetch fails), *Online* only, or
  *Offline* only. And Translation: *Random* (a different one each
  minute, the default) or one fixed translation from the list in
  `bible_dict.py` (ASV, KJV, LSV, Cambridge Paragraph, RV, Brenton LXX,
  FBV, BSB, WEB, T4T, Douay-Rheims). Note the offline bundle is the
  ASV, so when it serves a verse the on-screen label truthfully says
  ASV.
- **System** — the Pi's current IP address, an **Update now** button
  (see "Updating" below), and Reboot and Shut down buttons.

Changes save to `config.json` next to the program. If you edit
`config.json` by hand, do it while the clock is stopped — the program
reads it at startup and only rewrites it when a setting changes.

## The hidden touch buttons

Six transparent buttons sit in the corners of the clock screen. They
reveal themselves when a mouse hovers over them (on the touchscreen,
touch the corner):

- Upper right: 12/24 hour display
- Below it: Light or Dark display mode
- Below that: change display mode based on time (schedule on/off)
- Upper left: Quit to desktop
- Lower right: Reboot the Pi
- Lower left: Shut down the Pi

## Step 10 — Frame it

Mount the display in your case or frame. Two tips from the
development build:

- Use the Screen Configuration orientation flip (Step 3) so the
  display's power plug points down or out the back, whichever your
  frame wants.
- A 90 degree USB adapter on the display's power lead makes the back
  of the frame much cleaner.

## Updating

The clock checks GitHub once an hour for a newer `version.txt`. When
one exists, the admin page shows an "update available" note. Nothing
ever installs itself.

1. Press **Update now** on the admin page.
2. **Wait for the result text.** The updater pulls the code, then
   verifies the install — the main program must be present, a sane
   size, and compile — and prints the verdict on the page.
3. Only then reboot (the page's Reboot button) to run the new code.

Two rules that keep updates boring:

- **Never reboot while a pull is running.** A reboot mid-pull can
  leave files half-written. The Reboot and Shut down buttons refuse
  while an update is in progress — let it finish.
- **Never `sudo git pull` by hand.** Root-owned files in the folder
  make later updates fail with "Permission denied". If that has
  already happened, fix the ownership once:

  ```
  sudo chown -R pi /home/pi/bible_clock
  ```

  (Use your own username and folder if you changed them.)

## Moving the clock to a new network

Because `comitup` was installed in Step 4, moving house or changing
routers needs no keyboard or monitor:

1. Power the clock up where the new network is. When it can't join a
   known network, it broadcasts its own Wi-Fi access point (named
   `comitup-` followed by a number).
2. Join that access point from a phone or laptop and open the setup
   page it offers; pick your new network and enter its password.
3. The Pi joins the new network, and the clock shows its new admin
   address on screen for ~45 seconds after startup, as in Step 8.

## Troubleshooting

- **The screen shows only the time, no verse.** For that hour and
  minute there may be no matching chapter and verse, or the online
  fetch failed. Set Verse source to *Auto* or *Offline* in the admin
  so the bundled ASV covers gaps.
- **Admin page won't load.** Use the address the clock shows on
  screen at startup, or run Project Finder on the network to find the
  clock's current IP. Confirm you're on the same network.
- **Brightness sliders do nothing.** Your panel doesn't answer any of
  the control routes. On the Pi, `brightnessctl -l` lists backlight
  devices and `ddcutil detect` lists DDC/CI displays; if both come
  back empty, that panel can only be dimmed by its own controls.
- **Update fails with "Permission denied".** A past `sudo git pull`
  left root-owned files — run the `chown` fix under "Updating" above,
  then press Update now again.
- **The clock won't start at all after an interrupted update.** Move
  the folder aside and clone fresh, keeping your settings file:

  ```
  cd ~
  mv bible_clock bible_clock_broken
  git clone https://github.com/markyharris/bible_clock.git
  cp bible_clock_broken/config.json bible_clock/
  cd bible_clock
  python3 bible_clock.py
  ```

  Delete `bible_clock_broken` once the clock is running again.

## Files in this repo

- `bible_clock.py` — the whole clock: display, verse fetching, web
  admin, updater
- `bible_dict.py` — the translations the clock can pick from, with the
  font for each
- `bible_structure.py` — the books, chapters and verse counts used to
  match the time
- `bible_asv.json` — the bundled offline Bible (ASV, public domain);
  rebuild or refresh it with `tools/build_offline_bible.py`
- `config.json` — your settings (created next to the program on first
  run; older `config.py` settings are migrated automatically)
- `version.txt` — the version the hourly update check compares
  against GitHub
- `autostart_instructions.txt` — boot autostart and desktop shortcut
- `touchscreen 5inch instructions.txt` — notes for the older
  GPIO-ribbon touch display variant
- `bible_icon.png` — icon for the desktop shortcut
- `HOWTO.md` — this guide; `README.md` — project overview
