# Bible Verse Clock v0.6 - Mark Harris
# Based on API at https://github.com/wldeh/bible-api
# tkinter color chart; https://cs111.wellesley.edu/archive/cs111_fall14/public_html/labs/lab12/tkintercolor.html
# This version displays to cmd line and to Display in Full Screen Mode
# See file 'autostart_instructions.txt' to setup RPi to automatically execute bible_clock.py
# See file 'config.json' (created next to this script on first run) to change colors, borders etc.
# See file 'bible_dict' for available bible versions from API, as well as fonts used.
# sudo apt install brightnessctl, sudo brightnessctl set <percentage>% for touch screen calibration
# Light and Dark modes now available.

# Imports
import sys
import os
import requests
import subprocess
import getpass
import py_compile
import glob
import shutil
import tempfile
import json
import re
import socket
import threading
import html
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time
import random
import tkinter as tk
from tkinter import *
from tkinter import font as tkfont
from time import strftime
from bible_structure import *
from bible_dict import *

# ------------------------------------------------------------------
# Settings
#
# Settings live in config.json next to this script. On first run
# they come from the old config.py if it is there (one-time
# migration) or from the defaults below. The file is rewritten
# only when a setting actually changes, and the write is atomic
# (temp file + rename), so a power cut mid-save cannot leave a
# half-written file behind. The old code rewrote config.py on
# every save call - several times a minute - which wore the SD
# card and risked exactly that corruption.
# ------------------------------------------------------------------
SETTING_NAMES = [
    "hour_12", "light_dark_mode", "use_screen_mode",
    "light_mode_on", "dark_mode_on",
    "dark_bg_color", "dark_msg_color", "dark_label_color",
    "light_bg_color", "light_msg_color", "light_label_color",
    "bg_color", "msg_color", "label_color", "line_color",
    "border_color", "y_offset", "bdr_width",
    "font_label_size", "font_msg_size", "debug_toggle",
    "verse_source", "font_label", "font_msg", "theme", "translation",
    "brightness_day", "brightness_night",
]

DEFAULT_SETTINGS = {
    "hour_12": 1, "light_dark_mode": 1, "use_screen_mode": 1,
    "light_mode_on": "0730", "dark_mode_on": "2100",
    "dark_bg_color": "black", "dark_msg_color": "white",
    "dark_label_color": "orange",
    "light_bg_color": "navajo white", "light_msg_color": "black",
    "light_label_color": "red4",
    "bg_color": "navajo white", "msg_color": "black",
    "label_color": "red4", "line_color": "light grey",
    "border_color": "red4", "y_offset": 5, "bdr_width": 15,
    "font_label_size": 72, "font_msg_size": 36, "debug_toggle": 0,
    "verse_source": "auto", "translation": "random",
    "brightness_day": 100, "brightness_night": 35,
    "font_label": "FreeSerif", "font_msg": "FreeSerif", "theme": "classic",
}

_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_JSON_PATH = os.path.join(_SCRIPT_DIR, "config.json")


def load_settings():
    """Settings dict: config.json if present, else the legacy
    config.py values, else the defaults. Missing keys fall back
    to the defaults, so a partial or older file still runs."""
    settings = dict(DEFAULT_SETTINGS)
    try:
        with open(CONFIG_JSON_PATH) as f:
            stored = json.load(f)
        for name in SETTING_NAMES:
            if name in stored:
                settings[name] = stored[name]
        return settings
    except (OSError, ValueError):
        pass
    try:
        import config as legacy_config
        for name in SETTING_NAMES:
            if hasattr(legacy_config, name):
                settings[name] = getattr(legacy_config, name)
    except ImportError:
        pass
    return settings


globals().update(load_settings())

if verse_source not in ("auto", "online", "offline"):
    verse_source = "auto" # unknown value in the settings - use the default behavior

if translation != "random" and translation not in bible_versions:
    translation = "random" # unknown pinned translation - back to random

# The bundled offline copy is the American Standard Version:
# public domain, and the API's own default translation. Its
# display name and font come from bible_dict, like any version.
OFFLINE_BIBLE_PATH = os.path.join(_SCRIPT_DIR, "bible_asv.json")
OFFLINE_VERSION_NAME, OFFLINE_VERSION_FONT = next(
    ((v[0], v[1]) for v in bible_versions.values() if v[2] == "en-asv"),
    ("American Standard Version", "FreeSerif"))

VERSION = "0.7.0"
VERSION_URL = "https://raw.githubusercontent.com/markyharris/bible_clock/main/version.txt"

# Display themes. A theme is a preset bundle of the ordinary
# color/font settings: light and dark palettes (background, time /
# book label, verse text) plus the divider line, border and the
# two display fonts. Applying one (from the web admin) copies its
# values into those settings and saves; editing a color or font
# afterwards marks the theme "custom". "Classic" is the look the
# clock shipped with (the Tk color names as hex equivalents).
THEMES = {
    "classic": {
        "label": "Classic",
        "light": {"bg": "#FFDEAD", "label": "#8B0000", "msg": "#000000"},
        "dark": {"bg": "#000000", "label": "#FFA500", "msg": "#FFFFFF"},
        "line": "#D3D3D3", "border": "#8B0000",
        "font_label": "FreeSerif", "font_msg": "FreeSerif",
    },
    "parchment": {
        "label": "Parchment",
        "light": {"bg": "#F5EBCB", "label": "#7A4A21", "msg": "#463322"},
        "dark": {"bg": "#241A12", "label": "#E3B778", "msg": "#EDE0C8"},
        "line": "#C8A165", "border": "#7A4A21",
        "font_label": "P052", "font_msg": "P052",
    },
    "midnight": {
        "label": "Midnight",
        "light": {"bg": "#DCE7F5", "label": "#1E3A5F", "msg": "#22344D"},
        "dark": {"bg": "#0A1428", "label": "#E8C97A", "msg": "#C7D5EA"},
        "line": "#33507E", "border": "#1E3A5F",
        "font_label": "C059", "font_msg": "C059",
    },
    "slate": {
        "label": "Slate",
        "light": {"bg": "#F2F3F5", "label": "#23272E", "msg": "#3B4149"},
        "dark": {"bg": "#14161A", "label": "#E8EAED", "msg": "#C3C9D1"},
        "line": "#9AA1AB", "border": "#3B4149",
        "font_label": "DejaVu Sans", "font_msg": "DejaVu Sans",
    },
    "burgundy": {
        "label": "Burgundy & Gold",
        "light": {"bg": "#FAF0DC", "label": "#701627", "msg": "#47222E"},
        "dark": {"bg": "#26090F", "label": "#E9C46A", "msg": "#EBDCC3"},
        "line": "#B08D57", "border": "#701627",
        "font_label": "URW Bookman", "font_msg": "URW Bookman",
    },
}

# Fonts offered in the admin: families that ship with Raspberry Pi
# OS (the URW base set, DejaVu and Liberation).
FONT_CHOICES = [
    "FreeSerif", "P052", "URW Bookman", "C059", "Nimbus Roman",
    "DejaVu Serif", "DejaVu Sans", "Liberation Serif", "Liberation Sans",
]

# The shipped settings use Tk color names; the web admin's color
# pickers need hex. Settings saved from the admin are hex already.
TK_NAME_HEX = {
    "black": "#000000", "white": "#FFFFFF", "navajo white": "#FFDEAD",
    "red4": "#8B0000", "orange": "#FFA500", "light grey": "#D3D3D3",
    "lightgray": "#D3D3D3",
}


def color_to_hex(value):
    """A setting color as #RRGGBB for the admin's color inputs."""
    v = str(value).strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v
    return TK_NAME_HEX.get(v.lower(), "#000000")


def apply_theme(name):
    """Load a theme's palettes and fonts into the settings.

    Returns True when the theme exists. The values land in the
    ordinary settings and are saved like any other change.
    """
    chosen = THEMES.get(name)
    if chosen is None:
        return False
    light, dark = chosen["light"], chosen["dark"]
    new_values = {
        "light_bg_color": light["bg"],
        "light_label_color": light["label"],
        "light_msg_color": light["msg"],
        "dark_bg_color": dark["bg"],
        "dark_label_color": dark["label"],
        "dark_msg_color": dark["msg"],
        "line_color": chosen["line"], "border_color": chosen["border"],
        "font_label": chosen["font_label"], "font_msg": chosen["font_msg"],
        "theme": name,
    }
    changed = False
    for key, value in new_values.items():
        if globals()[key] != value:
            globals()[key] = value
            changed = True
    if changed:
        update_display_settings()
    return True


def local_ip():
    """This Pi's LAN address (the one the admin page answers on)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


_update_state = {"checked": 0.0, "remote": None}


def _refresh_update_state():
    try:
        r = requests.get(VERSION_URL, timeout=8)
        if r.status_code == 200:
            _update_state["remote"] = r.text.strip()
    except Exception:
        pass
    _update_state["checked"] = time.time()


def update_available():
    """True when GitHub's version.txt is newer than VERSION.

    The check itself runs in a background thread at most once an
    hour; this returns the last known answer so callers (the admin
    page, /api/status) never block on the network. Nothing is ever
    installed automatically - the admin's Update now button is the
    owner's press, per the house rule.
    """
    if time.time() - _update_state["checked"] > 3600:
        _update_state["checked"] = time.time()
        threading.Thread(target=_refresh_update_state, daemon=True).start()
    remote = _update_state["remote"]
    return bool(remote) and remote != VERSION




# Routines

# ---------------------------------------------------------------------
# Panel brightness (Phase 5): a day level and a night level, applied
# whenever the light/dark mode changes, at startup, and when the
# admin saves new levels. "Night" is simply the clock's dark mode -
# one schedule drives both the palette and the panel.
#
# Routes, in order: a kernel backlight device (what brightnessctl
# drives, with a direct sysfs write as fallback), then DDC/CI via
# ddcutil, which is how most HDMI panels take brightness commands.
# If neither exists on the panel, the setting honestly does
# nothing - a warning is printed once, and the admin page says the
# same. Software gamma (xrandr) is deliberately not used: under
# Wayland it reports success while changing nothing.
_brightness_method = None   # "backlight" or "ddc", once one works
_brightness_applied = None  # last percent successfully set
_brightness_warned = False


def _run_quiet(cmd, text_in=None):
    try:
        return subprocess.run(cmd, input=text_in, capture_output=True,
                              text=True, timeout=25).returncode == 0
    except Exception:
        return False


def _try_backlight(pct):
    for base in sorted(glob.glob("/sys/class/backlight/*/")):
        try:
            max_b = int(open(base + "max_brightness").read().strip())
        except Exception:
            continue
        val = max(1, round(pct * max_b / 100))
        name = os.path.basename(base.rstrip("/"))
        if _run_quiet(["brightnessctl", "-d", name, "set", str(val)]):
            return True
        if _run_quiet(["sudo", "-n", "brightnessctl", "-d", name, "set", str(val)]):
            return True
        if _run_quiet(["sudo", "-n", "tee", base + "brightness"], text_in=str(val)):
            return True
    return False


def _try_ddc(pct):
    if not shutil.which("ddcutil"):
        return False
    return (_run_quiet(["ddcutil", "setvcp", "10", str(pct)])
            or _run_quiet(["sudo", "-n", "ddcutil", "setvcp", "10", str(pct)]))


def set_brightness(pct):
    """Set the panel brightness percent; True if a route worked."""
    global _brightness_method
    pct = max(1, min(100, int(pct)))
    order = ["backlight", "ddc"]
    if _brightness_method in order: # the known-good route first
        order.insert(0, order.pop(order.index(_brightness_method)))
    for method in order:
        ok = _try_backlight(pct) if method == "backlight" else _try_ddc(pct)
        if ok:
            _brightness_method = method
            return True
    return False


def apply_brightness():
    """Apply the level for the current light/dark mode, if changed."""
    global _brightness_applied, _brightness_warned
    target = brightness_day if light_dark_mode == 1 else brightness_night
    if target == _brightness_applied:
        return
    if set_brightness(target):
        _brightness_applied = target
    else:
        _brightness_applied = target # do not retry every tick
        if not _brightness_warned:
            _brightness_warned = True
            print("Brightness: no working control found (no backlight "
                  "device, no ddcutil) - the brightness settings have "
                  "no effect on this panel.")


def toggle_time_mode():
    global use_screen_mode

    if debug_toggle == 1:
        print('use_screen_mode',use_screen_mode)
        
    if use_screen_mode == 1:
        use_screen_mode = 0
        button6_text = "Light/Dark\nMode Off"
    else:
        use_screen_mode = 1
        button6_text = "Light/Dark\nMode On"
        
    invisible_button6.config(text=button6_text)
    update_display_settings()


def check_time_and_toggle(): # Set the light/dark mode from the configured window

    # if light_dark_mode = 1 then light, otherwise dark
    global light_dark_mode,bg_color,msg_color,label_color

    # Work out which mode the clock should be in right now, rather
    # than the old check that only fired when a tick landed exactly
    # on the configured minute (miss that minute - a slow fetch, a
    # reboot across the switch - and the mode never changed that
    # day). The light window runs from light_mode_on to dark_mode_on
    # and may wrap past midnight. Settings are 24-hour "HHMM".
    light_t = str(light_mode_on).zfill(4)
    dark_t = str(dark_mode_on).zfill(4)
    light_start = int(light_t[:2]) * 60 + int(light_t[2:])
    dark_start = int(dark_t[:2]) * 60 + int(dark_t[2:])
    now_minutes = int(time.strftime("%H")) * 60 + int(time.strftime("%M"))
    if light_start <= dark_start:
        want_light = light_start <= now_minutes < dark_start
    else:
        want_light = now_minutes >= light_start or now_minutes < dark_start
    desired_mode = 1 if want_light else 0

    if debug_toggle == 1: print("now=",now_minutes,"Light=",light_mode_on,"Dark=",dark_mode_on,"desired=",desired_mode)

    if desired_mode == light_dark_mode:
        # Already in the right mode - but still refresh the working
        # colors from the active palette, so color edits made in
        # the web admin land on the next tick instead of waiting
        # for the next light/dark flip. Nothing is saved here.
        if light_dark_mode == 1:
            bg_color = light_bg_color
            msg_color = light_msg_color
            label_color = light_label_color
        else:
            bg_color = dark_bg_color
            msg_color = dark_msg_color
            label_color = dark_label_color
        apply_brightness()
        return

    light_dark_mode = desired_mode
    if light_dark_mode == 1:
        bg_color = light_bg_color
        msg_color = light_msg_color
        label_color = light_label_color
        button5_text = "Light\nMode"
    else:
        bg_color = dark_bg_color
        msg_color = dark_msg_color
        label_color = dark_label_color
        button5_text = "Dark\nMode"

    invisible_button5.config(text=button5_text)
    update_display_settings()
    apply_brightness()


def screen_mode():
    global light_dark_mode,bg_color,msg_color,label_color

    if light_dark_mode == 1:
        light_dark_mode = 0
        bg_color = dark_bg_color
        msg_color = dark_msg_color
        label_color = dark_label_color

    else:
        light_dark_mode = 1
        bg_color = light_bg_color
        msg_color = light_msg_color
        label_color = light_label_color
        
    if light_dark_mode == 0:
        button5_text = "Dark\nMode" # newlines create a larger button
    else:
        button5_text = "Light\nMode"

    if debug_toggle == 1: print("light_dark_mode =",light_dark_mode)
    invisible_button5.config(text=button5_text) #
    update_display_settings()
    apply_brightness()


def api_book_name(book):
    """The API's form of a book name: lowercase, spaces removed.

    One exception: bible_structure calls the book "Psalm" but the
    API files it under "psalms" - without this, every Psalms pick
    404s and the clock shows just the time. The bundled offline
    copy uses this same form for its keys.
    """
    name = book.replace(" ", "").lower()
    return {"psalm": "psalms"}.get(name, name)


def get_verse(version_code="en-asv", book = "genesis", chapter = "1", verse_num = "1"):
    """Returns the text of a verse given book, chapter and verse number."""
    if debug_toggle == 1: print("https://cdn.jsdelivr.net/gh/wldeh/bible-api/bibles/"+version_code+"/books/"+book+"/chapters/"+chapter+"/verses/"+verse_num+".json") # debug
    response = requests.get("https://cdn.jsdelivr.net/gh/wldeh/bible-api/bibles/"+version_code+"/books/"+book+"/chapters/"+chapter+"/verses/"+verse_num+".json", timeout=10)
    data = response.json()
    return(data["text"])

_offline_bible = None # bundled ASV text, loaded on first use


def get_offline_verse(book, chapter, verse_num):
    """The bundled ASV text for a verse, or "" if unavailable.

    Takes the same arguments as get_verse (book in API form). The
    data file is loaded once, lazily, so a clock that never needs
    it never pays for it. A missing or unreadable file simply
    means no offline copy - the clock carries on as before.
    """
    global _offline_bible
    if _offline_bible is None:
        try:
            with open(OFFLINE_BIBLE_PATH, encoding="utf-8") as f:
                _offline_bible = json.load(f)
        except (OSError, ValueError):
            _offline_bible = {}
    return _offline_bible.get(book, {}).get(str(chapter), {}).get(str(verse_num), "")



def get_time():
    """Returns the current time, current hour and current minutes"""
    if hour_12 == 1:
        current_time = strftime('%-I:%M %p') # 12 hour format
        current_hour = strftime('%-I')
        current_minutes = strftime('%M')
    else:
        current_time = strftime('%-H:%M') # 24 hour format
        current_hour = strftime('%-H')
        current_minutes = strftime('%M')

    return(current_time, current_hour, current_minutes)


def ms_to_next_minute():
    """Milliseconds until just past the next minute boundary.

    Scheduling each update this way keeps the clock on the minute.
    The old fixed 60 s delay was added after the verse fetch
    returned, so the display drifted later by the fetch time.
    """
    return int((60 - (time.time() % 60)) * 1000) + 100


def get_verses(book, chapter):
    """Returns the number of verses for a given book and chapter."""
    # Search for the book
    for book_data in bible_structure:
        if book_data["book"].lower() == book.lower() or book_data["abbr"].lower() == book.lower():
            # Search for the chapter
            for chapter_data in book_data["chapters"]:
                if chapter_data["chapter"] == str(chapter):
                    return int(chapter_data["verses"]) # Return the number of verses in chapter


def get_random_bible_book():
    """Returns a random book name from bible_structure."""
    book_data = random.choice(bible_structure)
    return book_data["book"]
    

def draw_line(y = 10):
    """Create and draw horizontal separation line."""
    # Get the screen width
    screen_width = root.winfo_screenwidth()

    # Calculate the width for the line and canvas (2/3 of screen width)
    line_canvas_width = int(screen_width * (2 / 3))

    # Create the canvas
    # The height is set to a small value as it only needs to contain a horizontal line
    canvas_height = 6
    canvas = tk.Canvas(root, width=line_canvas_width, height=canvas_height, bg=bg_color, highlightthickness=0)
    canvas.pack()

    # Draw the horizontal line in the center of the canvas
    # The line starts at (0, y_center) and ends at (canvas_width, y_center)
    canvas.create_line(0, y, line_canvas_width, y, fill=line_color, width=4)


# Function to search dictionary by key and return value list
def get_bible_version_info(version_key):
    return version_key, bible_versions.get(version_key, ["Version not found", None, None])


# Function to return a random key and value list from the dictionary
def get_random_bible_version():
    key = random.choice(list(bible_versions.keys()))
    version_name, version_font, version_code = bible_versions[key]
    return key, version_name, version_font, version_code


def toggle_hours():
    global hour_12
    if hour_12 == 1:
        hour_12 = 0
    else:
        hour_12 = 1
    
    if hour_12 == 1:
        button1_text = "12\nHour" # newlines create a larger button
    else:
        button1_text = "24\nHour"

    invisible_button1.config(text=button1_text) #,bg=bg_color
    update_display_settings()


def quit_clock():
    print("Quitting Bible Clock to Desktop...")
    update_display_settings()
    sys.exit()
    
    
def shutdown_pi():
    if _update_in_progress:
        print("Shutdown refused: an update is in progress.")
        return
    print("Initiating Raspberry Pi shutdown...")
    update_display_settings()
    os.system("sudo shutdown -h now")


def reboot_pi():
    if _update_in_progress:
        print("Reboot refused: an update is in progress.")
        return
    print("System reboot initiated.")
    update_display_settings()
    # Plain orderly reboot. This used to be "reboot -n -f" - a
    # forced reboot that skips syncing the filesystems, which is
    # how the Dec 25, 2026 update got truncated to zero bytes:
    # files git had just written were still only in memory and
    # never reached the card. Never reintroduce those flags.
    subprocess.run(["sudo", "reboot"], check=True)


def collect_settings():
    """The current settings as a dict (the values in the globals)."""
    return {name: globals()[name] for name in SETTING_NAMES}


def update_display_settings(): # Save the settings, but only if one changed
    settings = collect_settings()
    try:
        with open(CONFIG_JSON_PATH) as f:
            if json.load(f) == settings:
                return settings # unchanged - leave the SD card alone
    except (OSError, ValueError):
        pass
    tmp_path = CONFIG_JSON_PATH + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(settings, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp_path, CONFIG_JSON_PATH) # atomic: no half-written config
    return settings


def check_label_len(book):
    if debug_toggle: print("length=",len(book))
    if len(book) >= 15:
        temp_font_size = font_label_size - 30
    else:
        temp_font_size = font_label_size
    if debug_toggle: print("font size=",temp_font_size)
    return temp_font_size


def check_verse_len(verse_text):
    # Thresholds must run high to low. The old order tested >= 200
    # first, so the >= 265 / >= 350 shrink steps and the <= 100 /
    # <= 50 grow steps could never be reached, and long verses
    # overflowed at nearly full size. (The old list had >= 350
    # twice, at -30 and -40; the -40 step is set at >= 450 here.)
    # The result is floored at 12: the deepest shrink on the
    # longest verses would otherwise go negative.
    n = len(verse_text)
    if n >= 450:
        temp_font_size = font_msg_size - 40
    elif n >= 350:
        temp_font_size = font_msg_size - 30
    elif n >= 265:
        temp_font_size = font_msg_size - 20
    elif n >= 200:
        temp_font_size = font_msg_size - 10
    elif n <= 50:
        temp_font_size = font_msg_size + 15
    elif n <= 100:
        temp_font_size = font_msg_size + 10
    else:
        temp_font_size = font_msg_size
    return max(12, temp_font_size)

 

def _wrapped_height(font, text, width):
    """Pixel height of text wrapped at width with font (greedy wrap)."""
    space = font.measure(" ")
    lines = 0
    for segment in text.split("\n"):
        words = segment.split()
        if not words:
            lines += 1
            continue
        lines += 1
        cur = font.measure(words[0])
        for word in words[1:]:
            w = font.measure(word)
            if cur + space + w <= width:
                cur += space + w
            else:
                lines += 1
                cur = w
    return lines * font.metrics("linespace")


def fit_verse_size(text, start_size):
    """Shrink a verse font size until the text fits the screen.

    check_verse_len's character-count ladder is a first guess, but
    it cannot know the real screen or the real font: some verses
    still wrapped to more lines than the display has room for, and
    the Message widget clipped the overflow at the top and bottom.
    This measures the actual font against the actual window and
    steps the size down until the wrapped text fits the space the
    book/time label leaves behind. It only ever shrinks - verses
    that already fit keep the ladder's size.
    """
    try:
        root.update_idletasks() # let the label settle so its height can be measured
        wrap_width = msg.winfo_width()
        if wrap_width < 100:
            wrap_width = root.winfo_screenwidth() - 40
        avail = (root.winfo_height() - clock_label.winfo_reqheight()
                 - 80)  # divider, borders, footer, breathing room
        size = start_size
        while size > 10: # floor below the ladder's 12: tiny beats clipped
            font = tkfont.Font(family=font_msg, size=size, slant="italic")
            if _wrapped_height(font, text, wrap_width) <= avail:
                break
            size -= 2
        return size
    except Exception:
        return start_size


def update_time():
    """Updates the clock label with the current time."""

    if use_screen_mode == 1:
        check_time_and_toggle() # Check the time to see if screen mode should change
    
    root.config(bg=bg_color)
    invisible_button1.config(bg=bg_color,fg=bg_color,activebackground=bg_color)
    invisible_button2.config(bg=bg_color,fg=bg_color,activebackground=bg_color)
    invisible_button3.config(bg=bg_color,fg=bg_color,activebackground=bg_color)
    invisible_button4.config(bg=bg_color,fg=bg_color,activebackground=bg_color)
    invisible_button5.config(bg=bg_color,fg=bg_color,activebackground=bg_color)
    invisible_button6.config(bg=bg_color,fg=bg_color,activebackground=bg_color)
    
    current_time, current_hour, current_minutes = get_time() # get time
    chapter = int(current_hour)
    if chapter == 0:
        chapter = 12 # midnight: there is no chapter 0 - the 12 AM chapter is 12
    chapter = str(chapter)
    top_of_hour = current_minutes == "00"
    minute_num = int(current_minutes)
    current_minutes = str(minute_num) # API form: no leading zero

    # Pick random Version to display along with font to use
    if translation == "random":
        version_key, version_name, version_font, version_code = get_random_bible_version()
    else:
        # Pinned from the admin page: same translation every minute.
        version_key = translation
        version_name, version_font, version_code = bible_versions[translation]
    if debug_toggle: print(version_key, version_name, version_font, version_code) # debug

    if top_of_hour:
        # No verse 0 exists, so the top of the hour shows the time
        # alone. (This used to be forced by asking the API for
        # verse "-1" and letting the call fail.)
        print("\033[1m\033[91m"+current_time+"\033[0m"+"\n")
        clock_label.config(
            text=current_time,
            fg=label_color,bg=bg_color,
            font=(font_label,
            font_label_size+10)
            )
        msg.config(
            text="",
            aspect=200,fg=msg_color,bg=bg_color,
            font=(font_msg,check_verse_len(""),"italic")
            )
        clock_label.after(ms_to_next_minute(), update_time)
        return

    # Pick random book to display. Check to see if the book has verse to display. If not try again.
    for j in range(len(bible_structure)):
        book_name = get_random_bible_book() # proper name as written, e.g. "1 Samuel"
        book_label = book_name # display it exactly as written
        book = api_book_name(book_name) # API form

        verses = get_verses(book_name, chapter) # matches on the full name
        if verses == None: # if None, get another random book name
            continue
        if minute_num > int(verses): # If there aren't enough verses in chapter repeat
            continue
        break

    # Get the verse text, honoring verse_source: "online" uses the
    # API only, "offline" uses the bundled ASV copy only, and
    # "auto" (the default) tries the API and falls back to the
    # bundled copy when the fetch fails or comes back empty - so
    # a Wi-Fi outage no longer leaves the clock showing just the
    # time. If nothing usable turns up, display the time alone.
    verse_text = ""
    fetch_error = None
    if verse_source != "offline":
        try:
            verse_text = get_verse(version_code, book, chapter, current_minutes) # Get verse from API
        except Exception as e:
            exc_type, exc_obj, exc_tb = sys.exc_info()
            fname = os.path.split(exc_tb.tb_frame.f_code.co_filename)[1]
            fetch_error = (e, exc_type, fname, exc_tb.tb_lineno)
            verse_text = ""
    if verse_text == "" and verse_source != "online":
        offline_text = get_offline_verse(book, chapter, current_minutes)
        if offline_text != "":
            verse_text = offline_text
            version_name = OFFLINE_VERSION_NAME # the bundled copy is the ASV
            version_font = OFFLINE_VERSION_FONT
            fetch_error = None
    if verse_text != "":
        print(f"\033[1m\033[91m{book_label} {chapter}:{current_minutes}\033[0m - {verse_text}\n")
    elif fetch_error is not None:
        e, exc_type, fname, tb_lineno = fetch_error
        error_info = exc_type, fname, tb_lineno
        print("\033[1m\033[91m"+current_time+str(error_info)+"\033[0m"+"\n") # if there isn't a usable book, chapter, verse, then display time only

        if debug_toggle == 1:
            verse_text = "Exception: "+str(e)+", "+str(exc_type)+", "+str(fname)+", "+str(tb_lineno)
        else: # If error occurred, display the current time alone.
            verse_text = ""

        clock_label.config(
            text=current_time,
            fg=label_color,bg=bg_color,
            font=(font_label,
            font_label_size+10)
            )

        msg.config(
            text = verse_text,
            aspect=200,fg=msg_color,bg=bg_color,
            font=(font_msg,check_verse_len(verse_text),"italic")
            )
    elif verse_source == "online":
        print("\033[1m\033[91m"+current_time+"\033[0m"+"\n") # the API answered but had no text - display time only
        verse_text = ":::"
    else:
        # The bundled copy had nothing for this reference (its data
        # file missing?) - display the current time alone.
        print("\033[1m\033[91m"+current_time+"\033[0m"+"\n")
        clock_label.config(
            text=current_time,
            fg=label_color,bg=bg_color,
            font=(font_label,
            font_label_size+10)
            )

        msg.config(
            text = "",
            aspect=200,fg=msg_color,bg=bg_color,
            font=(font_msg,check_verse_len(""),"italic")
            )
        verse_text = ""

    clock_label.after(ms_to_next_minute(), update_time) # Schedule the next update on the minute boundary
    if verse_text == "":
        return
    
    verse_text = '"'+verse_text+'"'
    if debug_toggle == 1:
        leng_of_verse = " - "+ str(len(verse_text)) # used only in debug mode
    else:
        leng_of_verse = ""
        
    clock_label.config(
        text=book_label+" "+chapter+":"+current_minutes,
        fg=label_color,bg=bg_color,
        font=(font_label,check_label_len(book_label+" "+chapter+":"+current_minutes))
        )
    
    full_text = verse_text+"\n"+version_name +leng_of_verse
    msg.config(
        text = full_text,
        aspect=200,fg=msg_color,bg=bg_color,
        font=(font_msg,fit_verse_size(full_text, check_verse_len(full_text)),"italic")
        )
    

def ensure_fullscreen(attempt=0):
    """Re-assert fullscreen during the first seconds after launch.

    On a cold boot the autostart entry can fire before the desktop's
    window manager is ready, and a fullscreen request made that
    early is silently dropped - the clock then opens at its natural
    (small) size and stays there (the 'reboot and hope' bug). This
    checks a few times over the first ~10 s and re-asks until the
    request lands; once fullscreen sticks, nothing changes.
    """
    try:
        if not root.attributes('-fullscreen'):
            sw = root.winfo_screenwidth()
            sh = root.winfo_screenheight()
            root.geometry(f"{sw}x{sh}+0+0")
            root.attributes('-fullscreen', True)
    except Exception:
        pass
    if attempt < 5:
        root.after(2000, ensure_fullscreen, attempt + 1)



# ------------------------------------------------------------------
# Web admin
#
# A small admin page served on port 5000 (the Pi project port) by
# a background thread, in the painter-clock style: headed sections
# with their own accent colors, sliders with live readouts, and
# every action returning to this page. It edits the same settings
# the touch screen does (config.json, saved only on change), so
# the two never fight. /api/status identifies the clock to the
# Project Finder. No login - like the other house projects, this
# page is for the home network only.
# ------------------------------------------------------------------
ADMIN_PORT = 5000
admin_note = None  # footer label announcing the admin address
_last_update_result = ""
_update_in_progress = False

COLOR_FIELDS = [
    ("light_bg_color", "Light background"),
    ("light_label_color", "Light time / book"),
    ("light_msg_color", "Light verse"),
    ("dark_bg_color", "Dark background"),
    ("dark_label_color", "Dark time / book"),
    ("dark_msg_color", "Dark verse"),
    ("line_color", "Divider line"),
    ("border_color", "Border"),
]

ADMIN_CSS = """
body { font-family: sans-serif; background: #14181d; color: #e8eaed;
       margin: 0; padding: 16px; }
.wrap { max-width: 640px; margin: 0 auto; }
header { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
header img { width: 44px; height: 44px; }
h1 { font-size: 22px; margin: 0; }
.sub { color: #9aa1ab; font-size: 13px; margin-top: 2px; }
section { background: #1d232b; border-radius: 10px; padding: 14px 16px;
          margin-bottom: 14px; border-top: 4px solid #555; }
section h2 { font-size: 15px; margin: 0 0 10px 0; text-transform: uppercase;
             letter-spacing: 1px; }
.s-display { border-top-color: #7aa2f7; } .s-display h2 { color: #7aa2f7; }
.s-colors { border-top-color: #2ac3de; } .s-colors h2 { color: #2ac3de; }
.s-themes { border-top-color: #e0af68; } .s-themes h2 { color: #e0af68; }
.s-schedule { border-top-color: #d9a441; } .s-schedule h2 { color: #d9a441; }
.s-verses { border-top-color: #9ece6a; } .s-verses h2 { color: #9ece6a; }
.s-bright { border-top-color: #ffc777; } .s-bright h2 { color: #ffc777; }
.s-system { border-top-color: #f7768e; } .s-system h2 { color: #f7768e; }
label { display: block; font-size: 13px; color: #c3c9d1; margin: 10px 0 4px; }
input[type=range] { width: 100%; }
output { color: #fff; font-weight: bold; }
select, input[type=time] { font-size: 15px; padding: 6px; border-radius: 6px;
  border: 1px solid #3a4048; background: #14181d; color: #e8eaed; width: 100%; }
input[type=color] { width: 64px; height: 36px; border: none; background: none; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 18px; }
.colorrow { display: flex; align-items: center; gap: 10px; }
button { font-size: 15px; padding: 9px 16px; border-radius: 8px; border: none;
         background: #2ac3de; color: #10222b; font-weight: bold; cursor: pointer; }
button.save { background: #9ece6a; color: #1c2a12; width: 100%; padding: 12px; }
button.danger { background: #f7768e; color: #2b1218; }
button.update { background: #e0af68; color: #2b2110; }
.themes { display: flex; flex-wrap: wrap; gap: 10px; }
.swatch { background: #14181d; border: 2px solid #3a4048; border-radius: 10px;
          padding: 8px; cursor: pointer; text-align: center; width: 104px; }
.swatch.active { border-color: #e0af68; }
.swatch .chips { display: flex; height: 26px; border-radius: 5px;
                 overflow: hidden; margin-bottom: 6px; }
.swatch .chips span { flex: 1; }
.swatch .tname { color: #e8eaed; font-size: 12.5px; font-weight: bold; }
.badge { display: inline-block; background: #e0af68; color: #2b2110;
         border-radius: 20px; padding: 2px 10px; font-size: 12.5px;
         font-weight: bold; }
.note { color: #9aa1ab; font-size: 12.5px; }
pre { background: #14181d; border-radius: 8px; padding: 10px; overflow-x: auto;
      font-size: 12.5px; white-space: pre-wrap; }
.sysrow { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 8px; }
"""


def _esc(value):
    return html.escape(str(value), quote=True)


def _time_value(hhmm):
    v = str(hhmm).zfill(4)
    return v[:2] + ":" + v[2:]


def admin_page():
    """The admin page HTML, built from the current settings."""
    ip = local_ip()
    admin_url = f"http://{ip}:{ADMIN_PORT}"
    p = []
    p.append("<!DOCTYPE html><html><head><meta charset='utf-8'>")
    p.append("<meta name='viewport' content='width=device-width, initial-scale=1'>")
    p.append("<title>Bible Clock Admin</title>")
    p.append("<link rel='icon' type='image/png' href='/icon.png'>")
    p.append(f"<style>{ADMIN_CSS}</style></head><body><div class='wrap'>")
    p.append("<header><img src='/icon.png' alt=''>")
    p.append(f"<div><h1>Bible Clock</h1><div class='sub'>Version {_esc(VERSION)}"
             f" &middot; {admin_url} &middot; bibleclock.local:{ADMIN_PORT}</div>")
    if update_available():
        remote = _update_state.get("remote") or ""
        p.append(f"<div style='margin-top:4px'><span class='badge'>"
                 f"Update available: v{_esc(remote)}</span></div>")
    p.append("</div></header>")

    # ---- Themes ----------------------------------------------------
    p.append("<section class='s-themes'><h2>Theme</h2><div class='themes'>")
    for key, t in THEMES.items():
        active = " active" if theme == key else ""
        p.append("<form method='post' action='/theme'>")
        p.append(f"<input type='hidden' name='theme' value='{_esc(key)}'>")
        p.append(f"<button type='submit' class='swatch{active}'>")
        p.append("<span class='chips'>"
                 f"<span style='background:{t['light']['bg']}'></span>"
                 f"<span style='background:{t['light']['label']}'></span>"
                 f"<span style='background:{t['dark']['bg']}'></span>"
                 f"<span style='background:{t['dark']['label']}'></span></span>")
        p.append(f"<span class='tname'>{_esc(t['label'])}</span></button></form>")
    p.append("</div>")
    if theme == "custom":
        p.append("<p class='note'>Current look: Custom - colors or fonts were "
                 "changed by hand after a theme was picked.</p>")
    p.append("<p class='note'>Picking a theme loads its colors and fonts into "
             "the settings below; you can still fine-tune them afterwards.</p>")
    p.append("</section>")

    # ---- One settings form: Display, Colors, Schedule, Verses -------
    p.append("<form method='post' action='/settings'>")
    p.append("<section class='s-display'><h2>Display</h2>")
    p.append("<label>Time / book size: <output id='o-label-size'>"
             f"{font_label_size}</output></label>")
    p.append(f"<input type='range' name='font_label_size' min='30' max='120' "
             f"value='{font_label_size}' "
             "oninput='document.getElementById(\"o-label-size\").textContent=this.value'>")
    p.append("<label>Verse size: <output id='o-msg-size'>"
             f"{font_msg_size}</output></label>")
    p.append(f"<input type='range' name='font_msg_size' min='14' max='80' "
             f"value='{font_msg_size}' "
             "oninput='document.getElementById(\"o-msg-size\").textContent=this.value'>")
    for field, title in (("font_label", "Time / book font"),
                         ("font_msg", "Verse font")):
        p.append(f"<label>{title}</label><select name='{field}'>")
        for font in FONT_CHOICES:
            sel = " selected" if globals()[field] == font else ""
            p.append(f"<option value='{_esc(font)}'{sel}>{_esc(font)}</option>")
        p.append("</select>")
    checked = " checked" if hour_12 == 1 else ""
    p.append(f"<label><input type='checkbox' name='hour_12'{checked}> "
             "12-hour clock (uncheck for 24-hour)</label>")
    p.append("</section>")

    p.append("<section class='s-colors'><h2>Colors</h2><div class='grid'>")
    for field, title in COLOR_FIELDS:
        p.append(f"<div class='colorrow'><input type='color' name='{field}' "
                 f"value='{_esc(color_to_hex(globals()[field]))}'>"
                 f"<label style='margin:0'>{title}</label></div>")
    p.append("</div><p class='note'>Colors land on the next minute tick. "
             "The divider line is drawn at startup, so its color takes "
             "effect when the clock restarts.</p></section>")

    p.append("<section class='s-schedule'><h2>Light / Dark Schedule</h2>")
    checked = " checked" if use_screen_mode == 1 else ""
    p.append(f"<label><input type='checkbox' name='use_screen_mode'{checked}> "
             "Switch light / dark by time of day</label>")
    p.append("<label>Light mode starts</label>")
    p.append(f"<input type='time' name='light_mode_on' "
             f"value='{_esc(_time_value(light_mode_on))}'>")
    p.append("<label>Dark mode starts</label>")
    p.append(f"<input type='time' name='dark_mode_on' "
             f"value='{_esc(_time_value(dark_mode_on))}'>")
    p.append("</section>")

    p.append("<section class='s-bright'><h2>Brightness</h2>")
    p.append(f"<label>Day brightness: <span id='o-brightness_day'>{brightness_day}</span>%</label>")
    p.append(f"<input type='range' name='brightness_day' min='10' max='100' "
             f"value='{brightness_day}' "
             f"oninput=\"document.getElementById('o-brightness_day').textContent=this.value\">")
    p.append(f"<label>Night brightness: <span id='o-brightness_night'>{brightness_night}</span>%</label>")
    p.append(f"<input type='range' name='brightness_night' min='5' max='100' "
             f"value='{brightness_night}' "
             f"oninput=\"document.getElementById('o-brightness_night').textContent=this.value\">")
    p.append("<p class='note'>Night brightness follows the dark mode schedule "
             "above. It drives the panel itself (backlight or DDC); if this "
             "display offers neither, the sliders have no effect.</p>")
    p.append("</section>")

    p.append("<section class='s-verses'><h2>Verses</h2>")
    p.append("<label>Where verses come from</label>")
    p.append("<select name='verse_source'>")
    for value, title in (("auto", "Auto - online first, bundled copy as backup"),
                         ("online", "Online only"),
                         ("offline", "Offline only - bundled ASV")):
        sel = " selected" if verse_source == value else ""
        p.append(f"<option value='{value}'{sel}>{title}</option>")
    p.append("</select>")
    p.append("<label>Translation</label>")
    p.append("<select name='translation'>")
    sel = " selected" if translation == "random" else ""
    p.append(f"<option value='random'{sel}>Random - a different one each minute</option>")
    for key, info in sorted(bible_versions.items(), key=lambda kv: kv[1][0]):
        sel = " selected" if translation == key else ""
        p.append(f"<option value='{_esc(key)}'{sel}>{_esc(info[0])} ({_esc(key)})</option>")
    p.append("</select>")
    p.append("<p class='note'>Pin one translation, or leave it on Random. "
             "The bundled offline copy is the ASV, so with no internet the "
             "clock shows ASV and labels it as such.</p>")
    p.append("</section>")
    p.append("<button type='submit' class='save'>Save settings</button>")
    p.append("</form>")

    # ---- System -------------------------------------------------------
    p.append("<section class='s-system'><h2>System</h2>")
    p.append(f"<div>Admin page: {admin_url} (also bibleclock.local:{ADMIN_PORT})</div>")
    p.append(f"<div>Version: {_esc(VERSION)}</div>")
    if update_available():
        remote = _update_state.get("remote") or ""
        p.append(f"<div style='margin-top:6px'><span class='badge'>"
                 f"Update available: v{_esc(remote)}</span></div>")
    else:
        p.append("<div>The clock is up to date.</div>")
    # The Update now button is always on the page, not just when an
    # update is flagged - a control you cannot see until it matters
    # is a control you cannot find. Pressing it when up to date is
    # harmless: git pull just reports that there is nothing to do.
    p.append("<form method='post' action='/update' style='margin-top:8px'>"
             "<button type='submit' class='update'>Update now</button></form>")
    p.append("<p class='note'>Update now pulls the latest code from GitHub and "
             "shows the result here. Reboot afterwards to run it.</p>")
    if _last_update_result:
        p.append(f"<pre>{_esc(_last_update_result)}</pre>")
    p.append("<div class='sysrow'>")
    p.append("<form method='post' action='/reboot'>"
             "<button type='submit' onclick='return confirm(\"Reboot the clock?\")'>"
             "Reboot</button></form>")
    p.append("<form method='post' action='/shutdown'>"
             "<button type='submit' class='danger' "
             "onclick='return confirm(\"Shut the clock down?\")'>"
             "Shut down</button></form>")
    p.append("</div></section>")
    p.append("</div></body></html>")
    return "".join(p)


def apply_settings_form(form):
    """Apply one admin settings submission to the live settings.

    Only values that actually changed are written, and the file is
    saved once at the end - the same rule the touch screen follows.
    """
    changed = False
    theme_touched = False

    def setv(name, value, theme_control=False):
        nonlocal changed, theme_touched
        if globals()[name] != value:
            globals()[name] = value
            changed = True
            if theme_control:
                theme_touched = True

    setv("hour_12", 1 if "hour_12" in form else 0)
    setv("use_screen_mode", 1 if "use_screen_mode" in form else 0)
    for name, lo, hi in (("font_label_size", 30, 120),
                         ("font_msg_size", 14, 80),
                         ("brightness_day", 10, 100),
                         ("brightness_night", 5, 100)):
        if name in form:
            try:
                setv(name, max(lo, min(hi, int(form[name]))))
            except ValueError:
                pass
    if form.get("font_label") in FONT_CHOICES:
        setv("font_label", form["font_label"], theme_control=True)
    if form.get("font_msg") in FONT_CHOICES:
        setv("font_msg", form["font_msg"], theme_control=True)
    if form.get("verse_source") in ("auto", "online", "offline"):
        setv("verse_source", form["verse_source"])
    if form.get("translation") == "random" or form.get("translation") in bible_versions:
        setv("translation", form["translation"])
    for name in ("light_mode_on", "dark_mode_on"):
        v = form.get(name, "").replace(":", "")
        if len(v) == 4 and v.isdigit():
            setv(name, v)
    for name, _title in COLOR_FIELDS:
        v = form.get(name, "")
        if re.fullmatch(r"#[0-9a-fA-F]{6}", v or ""):
            setv(name, v, theme_control=True)
    if theme_touched and theme != "custom":
        setv("theme", "custom")
    if changed:
        update_display_settings()
    apply_brightness() # if a level changed, show it now


def _verify_install():
    """Check the code on disk is whole (post-update sanity check).

    Born of the Dec 25, 2026 incident: an interrupted update left
    bible_clock.py at 0 bytes and the clock silently dead. A pull
    reporting success is not proof the files survived - this
    checks the main file exists at a sane size and compiles.
    """
    path = os.path.join(_SCRIPT_DIR, "bible_clock.py")
    try:
        size = os.path.getsize(path)
        if size < 10000:
            return False, f"bible_clock.py is only {size} bytes (expected about 53,000)"
        py_compile.compile(path,
                           cfile=os.path.join(tempfile.gettempdir(), "bc_verify.pyc"),
                           doraise=True)
        return True, f"bible_clock.py is whole ({size:,} bytes) and compiles"
    except Exception as e:
        return False, f"bible_clock.py failed its check: {e}"


def run_update():
    """The admin's Update now: pull the latest code from GitHub.

    The result is shown on the admin page; the owner reboots from
    the same page when ready. Nothing here runs on its own.
    """
    global _last_update_result, _update_in_progress
    if _update_in_progress:
        _last_update_result = "An update is already running - wait for its result."
        return
    _update_in_progress = True
    try:
        try:
            proc = subprocess.run(["git", "-C", _SCRIPT_DIR, "pull"],
                                  capture_output=True, text=True, timeout=180)
            out = (proc.stdout + proc.stderr).strip()
            pulled = proc.returncode == 0
        except Exception as e:
            out = f"Update failed: {e}"
            pulled = False
        if not out:
            out = "git pull produced no output."
        if "Permission denied" in out:
            # Seen on Mark's Pi Dec 25, 2026: a past 'sudo git pull'
            # left files in .git owned by root, so the app (running
            # as the desktop user) cannot write FETCH_HEAD and every
            # update fails the same way. Name the one-time fix with
            # the real user and folder, not a placeholder.
            out += ("\n\nThe clock cannot write to its own code folder - some of "
                    "its files are owned by another user, usually from a past "
                    "'sudo git pull'. Fix it once from a terminal on the Pi:\n"
                    f"  sudo chown -R {getpass.getuser()} {_SCRIPT_DIR}\n"
                    "Then press Update now again, and run future manual pulls "
                    "without sudo.")
        ok, detail = _verify_install()
        if pulled:
            out += (f"\n\nCode check after the pull: {'OK' if ok else 'FAILED'}"
                    f" - {detail}.")
            if not ok:
                out += (" Do NOT reboot - the new code is damaged. Run Update "
                        "now again, or get help before restarting the clock.")
        else:
            out += ("\n\nThe pull did not complete, so the running code was "
                    f"not replaced. Code check on the files as they stand: "
                    f"{'OK' if ok else 'FAILED'} - {detail}.")
        _last_update_result = out[-1200:]
    finally:
        _update_in_progress = False


class AdminHandler(BaseHTTPRequestHandler):
    """Serves the admin page, /api/status and the icon."""

    def log_message(self, *args):
        pass  # keep the clock's console for verses

    def _send(self, code, body, content_type="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _redirect_home(self):
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/":
            self._send(200, admin_page())
        elif path == "/api/status":
            status = {
                "device": "bible-clock",
                "name": "Bible Clock",
                "version": VERSION,
                "update_available": update_available(),
                "verse_source": verse_source, "translation": translation,
                "brightness_day": brightness_day, "brightness_night": brightness_night,
                "theme": theme,
                "ip": local_ip(),
            }
            self._send(200, json.dumps(status), "application/json")
        elif path == "/icon.png":
            try:
                with open(os.path.join(_SCRIPT_DIR, "bible_icon.png"), "rb") as f:
                    self._send(200, f.read(), "image/png")
            except OSError:
                self._send(404, "no icon")
        else:
            self._send(404, "not found")

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8", "replace")
        form = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
        if path == "/settings":
            apply_settings_form(form)
            self._redirect_home()
        elif path == "/theme":
            apply_theme(form.get("theme", ""))
            self._redirect_home()
        elif path == "/update":
            run_update()
            self._redirect_home()
        elif path == "/reboot":
            if _update_in_progress:
                self._send(200, "<p>An update is in progress - wait for its "
                                "result before rebooting.</p>")
            else:
                self._send(200, "<p>Rebooting - the clock will be back in a moment.</p>")
                threading.Timer(1.0, reboot_pi).start()
        elif path == "/shutdown":
            if _update_in_progress:
                self._send(200, "<p>An update is in progress - wait for its "
                                "result before shutting down.</p>")
            else:
                self._send(200, "<p>Shutting down.</p>")
                threading.Timer(1.0, shutdown_pi).start()
        else:
            self._send(404, "not found")


def start_admin_server():
    """Start the web admin in a background thread (never fatal)."""
    try:
        server = ThreadingHTTPServer(("0.0.0.0", ADMIN_PORT), AdminHandler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(f"Web admin listening on port {ADMIN_PORT}")
    except Exception as e:
        print(f"Web admin failed to start: {e}")


def announce_admin_address(attempt=0):
    """Show the admin address on screen once the network is up.

    This is the 'you just joined a network - here is your admin
    page' moment: the address stays up for about 45 s, then the
    footer clears. Retries for the first couple of minutes while
    Wi-Fi settles.
    """
    if admin_note is None:
        return
    ip = local_ip()
    if ip != "127.0.0.1":
        note = (f"Admin page: http://{ip}:{ADMIN_PORT}   "
                f"(or bibleclock.local:{ADMIN_PORT})")
        admin_note.config(text=note)
        print(note)
        root.after(45000, lambda: admin_note.config(text=""))
    elif attempt < 45:
        root.after(2000, announce_admin_address, attempt + 1)


# Main Execution
if __name__ == "__main__":
    # Create the main window using tkinter
    root = tk.Tk()
    # Size the window to the screen explicitly as well as asking
    # for fullscreen: if the fullscreen request is dropped (see
    # ensure_fullscreen), the window still opens full-size instead
    # of shrinking to fit its contents.
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{sw}x{sh}+0+0")
    root.attributes('-fullscreen', True)
    root.title("Bible Clock")
    root.configure(bg=bg_color, cursor="none", borderwidth=bdr_width, relief="groove") # arrow

    # Create Widgets
    # Create a Label widget to display the Book and time 
    clock_label = tk.Label(
        root,
        font=(font_label, font_label_size, 'bold'),
        background=bg_color,
        foreground=msg_color
    )
    clock_label.pack(anchor='center', expand=True)  # Center the label in the window
    
    root.update_idletasks() # Update the window to get accurate dimensions
    draw_line(y_offset) # pass the Y coordinate

     
    # Create a Message widget to display the Verse Text
    msg = Message(root,
        background=bg_color,
        foreground=msg_color,
        font=(font_msg, font_msg_size),
        width=sw-40 # wrap at (nearly) the full screen width: fewest lines, least height
    )
    msg.pack(anchor='center', expand=True)
    
    # Create hidden buttons
    # 12/24 hour button hidden in upper right corner
    if hour_12 == 1:
        button1_text = "12\nHour"  # use newlines to make the button bigger for fingers
    else:
        button1_text = "24\nHour"  # use newlines to make the button bigger for fingers
    invisible_button1 = tk.Button(root, text=button1_text, command=lambda: toggle_hours(),
                                 bg=bg_color, fg=bg_color, borderwidth=0, 
                                 activebackground=bg_color, activeforeground="dark gray", highlightthickness=0)
    invisible_button1.pack() # , side=tk.TOP, anchor=tk.SE pady=20
    # Place the button in the upper-right corner
    invisible_button1.place(relx=1.0, y=0, anchor="ne") 

    # quit program to desktop button hidden in upper left corner
    button2_text = "Quit\nClock" # use newlines to make the button bigger for fingers
    invisible_button2 = tk.Button(root, text=button2_text, command=lambda: quit_clock(),
                                 bg=bg_color, fg=bg_color, borderwidth=0, 
                                 activebackground=bg_color, activeforeground="dark gray", highlightthickness=0)
    invisible_button2.pack() # , side=tk.TOP, anchor=tk.SE pady=20
    # Place the button in the upper-right corner
    invisible_button2.place(relx=0, y=0) 


    # quit program to desktop button hidden in upper left corner
    button3_text = "Shut\ndown" # use newlines to make the button bigger for fingers
    invisible_button3 = tk.Button(root, text=button3_text, command=lambda: shutdown_pi(),
                                 bg=bg_color, fg=bg_color, borderwidth=0,
                                 activebackground=bg_color, activeforeground="dark gray", highlightthickness=0)
    invisible_button3.pack() # , side=tk.TOP, anchor=tk.SE pady=20
    # Place the button in the upper-right corner
    invisible_button3.place(relx=0.0, rely=1.0, anchor='sw') 


    # quit program to desktop button hidden in upper left corner
    button4_text = "Reboot\nRPi" # use newlines to make the button bigger for fingers
    invisible_button4 = tk.Button(root, text=button4_text, command=lambda: reboot_pi(),
                                 bg=bg_color, fg=bg_color, borderwidth=0, 
                                 activebackground=bg_color, activeforeground="dark gray", highlightthickness=0)
    invisible_button4.pack() # , side=tk.TOP, anchor=tk.SE pady=20
    # Place the button in the upper-right corner
    invisible_button4.place(relx=1.0, rely=1.0, anchor='se') 


    # light or dark screen mode button
    if light_dark_mode == 1:
        button5_text = "Light\nMode"  # use newlines to make the button bigger for fingers
    else:
        button5_text = "Dark\nMode"  # use newlines to make the button bigger for fingers
    invisible_button5 = tk.Button(root, text=button5_text, command=lambda: screen_mode(),
                                 bg=bg_color, fg=bg_color, borderwidth=0, 
                                 activebackground=bg_color, activeforeground="dark gray", highlightthickness=0)
    invisible_button5.pack() # , side=tk.TOP, anchor=tk.SE pady=20
    # Place the button in the upper-right corner
    invisible_button5.place(relx=1.0, y=40, anchor="ne") 

    # Light/Dark Mode based on time of day
    if use_screen_mode == 1:
        button6_text = "Light/Dark\nMode On"  # use newlines to make the button bigger for fingers
    else:
        button6_text = "Light/Dark\nMode Off"  # use newlines to make the button bigger for fingers
    invisible_button6 = tk.Button(root, text=button6_text, command=lambda: toggle_time_mode(),
                                 bg=bg_color, fg=bg_color, borderwidth=0, 
                                 activebackground=bg_color, activeforeground="dark gray", highlightthickness=0)
    invisible_button6.pack() # , side=tk.TOP, anchor=tk.SE pady=20
    # Place the button in the upper-right corner
    invisible_button6.place(relx=1.0, y=85, anchor="ne") 


    # Initial call to update the time and verse
    update_time()

    # Guard against the boot-time fullscreen race
    ensure_fullscreen()

    # Footer announcing the web admin address on screen for a
    # while after startup, so the owner can find the admin page
    # after a Wi-Fi join or a rehome; then start the admin server.
    admin_note = tk.Label(root, text="", background=bg_color,
                          foreground=msg_color, font=(font_msg, 13))
    admin_note.pack(side="bottom", pady=4)
    announce_admin_address()
    start_admin_server()

    # Start the Tkinter event loop
    root.mainloop()

