# Bible Verse Clock v0.5 - Mark Harris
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
import json
import time
import random
import tkinter as tk
from tkinter import *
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
    "verse_source",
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
    "verse_source": "auto",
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

# The bundled offline copy is the American Standard Version:
# public domain, and the API's own default translation. Its
# display name and font come from bible_dict, like any version.
OFFLINE_BIBLE_PATH = os.path.join(_SCRIPT_DIR, "bible_asv.json")
OFFLINE_VERSION_NAME, OFFLINE_VERSION_FONT = next(
    ((v[0], v[1]) for v in bible_versions.values() if v[2] == "en-asv"),
    ("American Standard Version", "FreeSerif"))



# Routines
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
        return # already in the right mode; nothing to change or save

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
    print("Initiating Raspberry Pi shutdown...")
    update_display_settings()
    os.system("sudo shutdown -h now")


def reboot_pi():
    print("System reboot initiated.")
    update_display_settings()
    subprocess.run(["sudo", "reboot", "-n", "-f"], check=True)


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
    version_key, version_name, version_font, version_code = get_random_bible_version()
    if debug_toggle: print(version_key, version_name, version_font, version_code) # debug

    if top_of_hour:
        # No verse 0 exists, so the top of the hour shows the time
        # alone. (This used to be forced by asking the API for
        # verse "-1" and letting the call fail.)
        print("\033[1m\033[91m"+current_time+"\033[0m"+"\n")
        clock_label.config(
            text=current_time,
            fg=label_color,bg=bg_color,
            font=(version_font,
            font_label_size+10)
            )
        msg.config(
            text="",
            aspect=200,fg=msg_color,bg=bg_color,
            font=(version_font,check_verse_len(""),"italic")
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
            font=(version_font,
            font_label_size+10)
            )

        msg.config(
            text = verse_text,
            aspect=200,fg=msg_color,bg=bg_color,
            font=(version_font,check_verse_len(verse_text),"italic")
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
            font=(version_font,
            font_label_size+10)
            )

        msg.config(
            text = "",
            aspect=200,fg=msg_color,bg=bg_color,
            font=(version_font,check_verse_len(""),"italic")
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
        font=(version_font,check_label_len(book_label+" "+chapter+":"+current_minutes))
        )
    
    msg.config(
        text = verse_text+"\n"+version_name +leng_of_verse,
        aspect=200,fg=msg_color,bg=bg_color,
        font=(version_font,check_verse_len(verse_text+"\n"+version_name +leng_of_verse),"italic")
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
        font=("Z003", font_label_size, 'bold'),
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
        font=("Z003", font_msg_size)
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

    # Start the Tkinter event loop
    root.mainloop()

