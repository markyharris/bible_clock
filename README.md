# Bible Verse Clock
Bible Verse Clock is an RPi project that displays the bible's Book, Chapter and Verse to indicate the current time.
This project is based on similar gadgets available for sale retail, albeit without the premium price.

The verses randomly change every minute to display a new Version and book.

Verses normally come from a free Bible API at https://github.com/wldeh/bible-api, and the clock also bundles an offline copy of the ASV, so it keeps showing verses even with no network at all (see the 'verse_source' setting below). There are many Bible versions to choose from. The software uses a dictionary listing 11 of the available versions. This file is called 'bible_dict.py' and can be edited to add or remove versions. By default the software randomly picks a Bible version, and book, each minute. If the same version is desired each time, pick it in the Translation setting on the web admin page (below) — no file editing needed.

If the verse is not properly returned from the API or if there is not a book, chapter and verse that matches the current time, then the current time alone will be displayed. Long verses are measured against the real screen and the font size steps down until the whole verse fits, so nothing is clipped at the top or bottom.

For the full step-by-step build — parts list, assembly, install and setup — see <a href="HOWTO.md">HOWTO.md</a>.

The software has 6 hidden buttons that can be touched to change the behavior. These 6 buttons are;
<ul>
<li>12/24 hour display (upper right hand corner) 
<li>Light or Dark Display Mode (below the previous button)
<li>Change Display Mode Based on Time (below the previous button)
<li>Quit to Desktop (Upper left hand corner)
<li>Reboot Raspberry Pi (Lower right hand corner)
<li>Shutdown Raspberry Pi (lower left hand corner)
</ul>

These buttons are transparent till the mouse is hovered over one of them. Then it will display the function. When the mouse is no longer over the area, the button hides again.

There is a config file (config.json, created next to the program the first time it runs) that keeps track of the desired behavior of the clock. This can be edited to change items like the times used to change between Light and Dark modes. Also you can change the colors used for both the Light and Dark display modes.

The clock bundles an offline copy of the American Standard Version (public domain) in 'bible_asv.json'. The 'verse_source' setting in config.json chooses where verses come from: "auto" (the default) uses the online API and falls back to the bundled copy when a fetch fails, "online" uses the API only, and "offline" uses the bundled copy only, so the clock keeps showing verses with no network at all. The bundled file can be rebuilt or refreshed by running 'tools/build_offline_bible.py'.

<b>Web admin:</b> the clock serves an admin page on port 5000 - http://&lt;the Pi's IP&gt;:5000, or http://bibleclock.local:5000 if the Pi's hostname is set to 'bibleclock' (sudo hostnamectl set-hostname bibleclock, then reboot). For the first ~45 seconds after startup the clock also shows the admin address at the bottom of its screen. From the admin page you can pick one of five display themes (Classic, Parchment, Midnight, Slate, Burgundy &amp; Gold), fine-tune colors and fonts, set the light/dark schedule, set separate day and night screen brightness (the night level follows the dark-mode schedule), choose the verse source and a fixed translation if you want one, and reboot or shut down the Pi. Themes are presets: picking one loads its colors and fonts into the ordinary settings, which can then be tweaked by hand (the theme then reads 'Custom'). The admin page also flags when an update is available on GitHub; nothing installs itself - press 'Update now' on the page to pull the latest code, then reboot to run it. After a pull the program checks that the new code arrived intact and reports the result on the page — wait for that result before rebooting, and never reboot while a pull is running. If you ever pull by hand from a terminal, do it as the normal user, never 'sudo git pull': root-owned files in the folder will break later updates. There is no login on the admin page; it is meant for your home network only. The clock answers /api/status with a JSON identity ('device': 'bible-clock'), so the Project Finder tool recognizes it.

<b>Rehoming (new Wi-Fi or new owner):</b> install Comitup once - 'sudo apt install comitup' - and the Pi offers its own setup access point and sign-in page whenever it cannot join a known network, so a new network never needs a keyboard, monitor or reflash. After it joins, the clock shows its admin address on screen as described above.

While the unit built during development used an <a href="https://www.elecrow.com/hdmi-5-inch-800x480-tft-display-for-raspberry-pi-b-p-1384.html?srsltid=AfmBOopdu3iTrjXjR9FxFRh_uzjL6nvhWNImvfrW12346wcKIUp9Ezqk" target="_blank">Elecrow 5 inch display</a>, the software was written in hopes that most any display size could be used. However this has not been widely tested. Your mileage may very. You can change the font sizes in the 'config.json' file and the font used in the 'bible_dict.py' to help adjust the look of the display to better work with different sizes of displays.<br>
<b>NOTE:</b> Edit 'config.json' while the clock is stopped, then start it again — settings are read at startup, and the program only rewrites the file when a setting changes from the touch screen. (Older versions kept settings in 'config.py' and rewrote it constantly; on first run the new version copies those values into 'config.json' automatically and uses that from then on.) 

The software was written to work with the latest version of the RPi operating system and imager; https://www.raspberrypi.com/software/. Most all of the dependecies are included with the latest image. The one that will need to be manually installed is 'Requests'. For information on installing this see; https://docs.python-requests.org/en/stable/user/install/

To make the process easier, the imager will ask if you would like to change settings. Answer 'Yes' and enable SSH, and Wifi for your system. Also, change the password for the RPi, to something like 'bible', rather than the ubiquitous 'raspberry'. You can watch this video for more info; https://youtu.be/yqGsOCZzXec?si=ecWkq4q0Hs-8otca

Using the information in the file 'autostart_instructions.txt' setup your RPi to automatically run 'bible_clock.py'. You can also add a shortcut to the Unix desktop if desired. An icon is provided that can be used as the icon on the desktop if desired. <b>NOTE:</b> On rare occasions the program would not display full screen when first powered up (the autostart beat the window manager, and the fullscreen request was dropped). The program now sizes itself to the screen explicitly and re-asserts fullscreen during its first seconds, so this should no longer occur.

Another tool to help with development is to enable VNC on your RPi and use RealVNC on your computer to help install and run Bible Verse Clock. To enable VNC, from the RPi's desktop select 'Preferences/Raspberry Pi Configuration/Interfaces' and enable 'VNC'. If it's not already, enable 'SSH' on the same page. This will give you 2 ways to remotely control your project.

Finally, If needed for your frame, use the display configuration menu on the desktop to invert the display so that the power plug is pointing down, rather than up. Go to 'Preferences/Screen Configuration'. When the next window appears, right click on the HDMI screen provided and select 'Orientation/Inverted'. This makes putting a frame together much easier. A 90 degree micro usb adapter really helped the display frame look clean. Obviously this is optional. 

<h2>Parts</h2>
<ul>
<li>Raspberry Pi 4 or 5 (2 GB or more is plenty) with its official 5 V power supply
<li>microSD card, 8 GB or larger (16–32 GB recommended)
<li>Elecrow 5 inch 800x480 HDMI touchscreen (development unit), or another HDMI display — touch is optional, but the on-screen corner buttons need it
<li>HDMI cable to suit the Pi (micro-HDMI on a Pi 4/5) and a USB cable for the display's touch and power
<li>A case or frame to suit the display (the development unit used a 3D printed case; a wood frame works too)
<li>Optional: a 90 degree USB adapter so the display's power cord exits the back of the frame
</ul>
<p>Full step-by-step build instructions are in <a href="HOWTO.md">HOWTO.md</a>.</p>

<h2>Summary of the build</h2>
<ul>
<li>Use the Raspberry Pi imager (https://www.raspberrypi.com/software/) to install the latest version of the OS onto an SD card. 8 gigs or bigger seem to work fine. Change the settings to enable SSH, Wifi and Password.
<li>Put SD card into the RPi and boot up. Give it time, since the first boot may take a while. It may be preferable to have it connected to a monitor and keyboard temporarily.
<li>Update the software if necessary on your RPi by entering the terminal program from the desktop and enter;<p></p>
<code>sudo apt update</code><p>
<code>sudo apt full-upgrade</code><p>
<code>sudo reboot</code>
</ul><p>
<b>Note:</b> you can also use the update mode on the desktop if you prefer.
  
<ul>
<li>Install the few extras the OS image does not carry;<p>
<code>sudo apt install -y git python3-requests comitup brightnessctl ddcutil</code>
<li>From the Terminal program, Clone the bible_clock software onto your RPi by entering<p>
<code>git clone https://github.com/markyharris/bible_clock.git</code><p>
<code>cd bible_clock</code>
<li>Test software by entering;<p>
<code>python3 bible_clock.py</code>
</ul><p>

Connect the display screen you plan to use.
If the display also is a touchscreen, then install the necessary driver and calibrate it. Also, as mentioned enable 'VNC' from the Preferences menu on the desktop. There is a file called 'touchscreen 5inch instructions.txt' that provides more info on setting up the touchscreen if needed.

The development unit built used a 5" touch display that mounted directly to RPi header, so a 90 degree power adapter was needed so the power cord came out the back.

Build a frame as desired. The development unit used a 3d printed case taken from Thingyverse, but a wood frame would be nice too.

Good luck and enjoy.
