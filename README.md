# Desktop Cat

A small pixel cat that lives on your **Windows or Mac** desktop, and now also on your
**[Android phone](#android)**. It walks and runs along
the taskbar (or above the Dock), sits, looks around, plays with a ball of yarn, naps, follows your
mouse if you want it to, and purrs when you pet it.

**New in 2.0: it lives on your windows.** On Windows the cat jumps onto your open
windows, walks along the top edge, naps there, rides along when you move the
window, and falls off when you close it.

**Five cats, five characters.** A picker opens when you start the app.

| Cat | Character |
|---|---|
| Grey Tabby | Curious explorer: always looking around and climbing |
| Orange Tabby | Pure chaos: runs, jumps, plays, never sits for long |
| Tuxedo | Very dignified: mostly sits, and has had enough after a few pets |
| Siamese | Never stops talking |
| Fluffy Grey | Professional napper |

**It notices you.** When nobody has used the computer for five minutes the cat
naps too, and greets you when you return. Late at night it gets sleepy.

![The five cats](docs/cats.png)

Built with Python and PySide6 (Qt). All artwork comes from the sprite sheets in
this repo.

![Desktop Cat demo](docs/demo.gif)

🎬 **Full "how to use" video:** download `desktop-cat-demo.mp4` (or the vertical
`desktop-cat-demo-vertical.mp4` for phones) from the
[latest release](../../releases/latest).

---

## Download and play (no Python needed)

### Windows

1. Open the **[Releases](../../releases/latest)** page and download
   **`DesktopCat-windows.zip`**.
2. Right-click the ZIP → **Extract All…**
3. Open the extracted `DesktopCat` folder and double-click **`DesktopCat.exe`**.
4. **Pick your cat** and press **Start**. Tick "Don't ask again" if you always
   want the same one. You can switch any time: right-click the cat →
   **Change cat…**

**One-click on/off button:**

1. Right-click the cat → **Create shortcut (one-click on/off)**. This adds a
   "Desktop Cat" shortcut with the cat logo to your Desktop and Start menu.
2. Right-click that shortcut → **Pin to taskbar**.
3. Now **one click on the cat logo in your taskbar turns the cat on**, and one
   more click turns it **off**.

(Opening `DesktopCat.exe` or the shortcut any other way works the same way:
start it to turn the cat on, start it again to turn it off. **Exit** in the
tray menu also works.)

> **Windows SmartScreen** may say "Windows protected your PC" because the exe
> isn't code-signed. Click **More info → Run anyway**. The app needs no
> installation and no admin rights, and it only writes its settings and log to
> `%APPDATA%\DesktopCat`. It works without internet; see [Privacy](#privacy)
> for the one optional request it makes.

To remove it, turn it off and delete the folder (and optionally
`%APPDATA%\DesktopCat`).

### Mac

1. Open the **[Releases](../../releases/latest)** page and download the zip for
   your Mac:
   - **`DesktopCat-mac-apple-silicon.zip`** for Macs with an Apple chip (M1 or
     newer), or
   - **`DesktopCat-mac-intel.zip`** for older Intel Macs.

   Not sure? Apple menu → **About This Mac**: "Chip: Apple M…" means Apple
   chip.
2. Double-click the zip to unpack it, then drag **DesktopCat** into your
   **Applications** folder.
3. Open DesktopCat. The first time, macOS blocks it because the app isn't
   signed with a paid Apple developer account. Click **Done**, then open
   **System Settings → Privacy & Security**, scroll down and click
   **Open Anyway** next to DesktopCat. (On macOS 14 and older: right-click the
   app → **Open** → **Open**.) You only need to do this once.
4. **Pick your cat** and press **Start**.

**On and off on a Mac:** use the cat icon in the **menu bar** (top right):
**Hide cat** / **Show cat**, or **Exit** to turn it off. Right-clicking the cat
has the same options, and **Quit** in the Dock works too. To start the cat when
you log in: **System Settings → General → Login Items** → add DesktopCat.

The Mac version is built and tested automatically on GitHub's Mac machines.
If something looks wrong on your Mac, please open an issue.

### Android

![Desktop Cat on Android](docs/android.png)

The cat walks around on top of your other apps. Needs Android 8 or newer.

1. On your phone, download
   **[DesktopCat-android.apk](https://github.com/Kevin19e/desktop-cat/releases/download/android-v1.1.0/DesktopCat-android.apk)**
   and open it.
2. Android asks if your browser may install apps. Allow it, go back and tap
   **Install**. Google Play Protect may warn that it does not know the app,
   because it does not come from the Play Store.
3. Open Desktop Cat, pick a cat, tap **Turn on** and allow **Display over other
   apps**.

**Tap** the cat to pet it, **drag** it to carry it, and **hold** it for food, play,
sleep, the focus timer and to turn it off. In the app you can also give it a name and
choose whether it walks around or stays where you put it. The Android cat never uses
the internet.

**It makes you take breaks.** After 30 minutes on your phone, your own cat grows huge,
lies down on your screen and sleeps there for 5 minutes. It tells you one minute
before, and you can always tap "5 more minutes" or "Not now". Every break you finish
brings one more cat next time, up to five. Only tapping and scrolling counts, so it does
not come in the middle of a film, and it waits while you are on a call or take a photo.
In the app you choose when it comes (or never) and how long it sleeps.

![The break cat: it tells you first, sleeps on your screen, praises you, and brings friends](docs/android-break.png)

**It notices your phone.** It dances to music, eats while the phone charges, gets sleepy
when the battery is low, chases the light of the flashlight and gets dizzy when you shake
the phone. At night (23:00 to 6:00) a sleeping cat sleeps on, unless you shake it. It needs
no extra permission for this: Android only tells it *that* something plays or shines, never
what. You can switch it off.

---

## Running from source

### Option 1: run.bat / run.sh (easiest)

1. Install **Python 3.10 or newer** from <https://www.python.org/downloads/>.
   During setup, tick **"Add python.exe to PATH"**.
2. **Windows:** double-click **`run.bat`**. **Mac/Linux:** open Terminal in
   this folder and run **`./run.sh`**.

The first start creates a private environment in `.venv` and downloads PySide6
(about 70 MB, needs internet once). Later starts are instant. The cat appears
above the taskbar (Windows) or the Dock (Mac), and a cat icon appears in the
system tray (Windows: you may have to click the `^` arrow next to the clock) or
the menu bar (Mac).

### Option 2: manually

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\pythonw main.py
```

On a Mac or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Command-line options: `--debug` (verbose log), `--reset` (ignore saved
settings for this run) and `--choose` (show the cat picker even if "Don't ask
again" was ticked).

### Option 3: build a standalone .exe

Double-click **`build.bat`**. It installs PyInstaller, runs the tests and
creates:

- `dist\DesktopCat\DesktopCat.exe` (default; copy the whole `dist\DesktopCat`
  folder, which starts quickly), or
- `dist\DesktopCat.exe` with `build.bat onefile` (a single file, which starts a
  little slower).

The exe needs no Python installation on the target PC.

To start the cat with Windows, right-click it → **More → Start with Windows**.
It then starts with your last cat, without showing the picker.

The Mac app (`DesktopCat.app`) is built by GitHub Actions on a Mac; see
`.github/workflows/build.yml` for the PyInstaller command if you want to build
it yourself.

---

## How to play

| Action | What happens |
|---|---|
| **Left-click** the cat | Pet it: it purrs with hearts |
| **Drag** the cat | It is picked up by the scruff, and falls back to the taskbar when you let go. A quick fling throws it a little |
| **Drop** the cat on a window's top edge | It stays up there (Windows) |
| **Close or shake** the window it stands on | It falls off |
| **Right-click** the cat | Interaction menu |
| Right-click → **Change cat…** | Switch to another of the five cats |
| Tray icon **left-click** | Show / hide the cat |
| Tray icon **right-click** | Tray menu |

**What should it do?** The top of the right-click menu has three modes:

| Mode | What the cat does |
|---|---|
| **Walk around** | Walks, runs, plays and climbs by itself |
| **Stay here** | Stays where you put it: sits, looks around and naps |
| **Follow the mouse** | Walks (or runs) to the mouse pointer and sits beside it |

**Name your cat…** gives each of the five cats its own name.

**Friendship:** petting, feeding, playing and focusing together make you better
friends, from *New friends* to *Inseparable*. It grows a little every day (at most
40 points), each cat counts separately, and good friends sometimes show you a heart
by themselves. The menu shows how close you are.

**Focus timer:** choose 15, 25 or 50 minutes. The cat naps next to you while you
work, then wakes up and tells you to take a break.

**Right-click menu:** name and friendship, the three modes, Pet, Feed, Play with
yarn, Jump, Climb a window, Sit, Go to sleep / Wake up, Focus timer, Change cat…,
Name your cat…, Climb windows by itself, Stay on the taskbar (gravity), Animation
speed, Cat size, Sound, More (Start with Windows, Hide during full-screen apps, Tell
me about new versions), Create shortcut (one-click on/off), Hide cat, Exit.

**Tray menu:** the same, without Jump, Climb and Sit, plus Bring cat back to screen
and Open log folder.

**On its own** the cat idles (breathing and blinking), sits, looks around,
walks or runs to random spots, plays with yarn and does little hops. It gets
sleepy over time, curls up for a nap with floating Zzz, then wakes up with a
stretch. Feeding, petting or playing with a sleeping cat wakes it first.

**Climbing (Windows only for now):** the cat needs a window with a visible top edge
and room above it. A maximised window has neither, so then it stays on the
taskbar. It climbs by itself only in **Walk around** mode; **Climb a
window** in the menu always works.

**Full-screen apps:** the cat steps aside for films, games and slides, and comes
back afterwards (Windows; can be switched off under **More**).

**Follow the mouse:** the cat walks (or runs, if you're far away) toward the mouse
pointer, then sits beside it looking up. It stops next to the pointer, never on
top of it, so it doesn't block your clicks.

**Gravity off:** the cat stays wherever you drop it, and when following the
cursor it walks to it anywhere on screen.

The cat never takes keyboard focus. Clicks on the transparent area around it
pass through to the window underneath, so it doesn't get in the way of your
work.

---

## Privacy

- To climb windows, the app asks Windows for their positions and types. It never
  reads window titles or contents.
- To know whether you are there, it asks how long ago the mouse or keyboard was
  last used, never what was typed.
- Once a day it asks GitHub for the newest version number, and shows a message if
  there is one. Nothing about you is sent and nothing is installed. Switch it off
  with **More → Tell me about new versions**.
- **On Android** it notices that you touch the screen (not where), that something plays,
  rings, charges, shines or shakes, and that the camera is in use (not what it sees). It
  keeps none of that, and it never uses the internet.

---

## Settings and logs

Settings (including the cats' names, your friendship and the last position) are saved automatically to
`settings.json` in:

- Windows: `%APPDATA%\DesktopCat`
- Mac: `~/Library/Application Support/DesktopCat`
- Linux: `~/.config/DesktopCat`

Delete that file, or start with `--reset`, to go back to defaults.

Logs are written to `logs/desktop_cat.log` in the same folder (rotating,
max ~2 MB). Use **Open log folder** in the tray menu. If the app ever reports
an error, that file has the details.

---

## Sprite sheet processing

| Cat | Sheet | Background |
|---|---|---|
| Grey Tabby | `cat_sprite_sheet.png` (1500×750) | transparent |
| Orange Tabby, Tuxedo, Siamese, Fluffy Grey | `sheets/*.png` (1774×887, one shared layout) | solid black |

Every frame on the sheets is surrounded by empty space, so frames were found
automatically, not guessed:

1. **Background.** The tabby sheet is already transparent. On the black
   sheets, near-black pixels connected to the image edge become transparent.
   Dark fur inside a cat (the tuxedo!) stays solid, and the 2 px blended edge
   gets partial transparency with its colour corrected, so there's no dark
   fringe. Label pills and their purple glow are blanked first.
2. Pixels with alpha ≥ 100 are grouped into connected shapes.
3. **Ignored:** animation labels, decorations (hearts, `!!`, sparkles, the
   mouse cursor, speed lines, separators) and the faint background haze.
4. The remaining shapes are cats. Each is assigned to an animation by its row
   and column on the sheet, then checked against the expected frame count.
   Cats that touch on the sheet (the Follow row's tails) are split at the
   narrowest column between them, or along their outlines where that would
   clip one.
5. Each frame keeps its own soft edge and is pasted **1:1, without any
   resampling**, into one canvas per cat. Frames are centred on the
   cat's body and stand on a common ground line, so nothing stretches and the
   cat doesn't jitter between frames. Run and jump keep the up-and-down motion
   drawn on the sheet.
6. The props in the tabby sheet's "Extra" panel (food bowl, heart, sparkle…)
   are cut out once and shared by all cats. The app/tray/exe icon is made from
   `logo.png`.

Result: `assets/cats/<cat>/*.png` (49 frames per cat) + `manifest.json`,
`assets/cats/skins.json`, `assets/props/*.png` and `assets/icons/cat.ico`.
Every frame of every cat can be checked in `docs/sprites_<cat>.png`.

| Animation | Frames | Used for |
|---|---|---|
| idle | 4 | breathing / blinking |
| sit | 3 | sitting |
| look_around | 4 | random behaviour, after landing |
| walk | 6 | walking |
| run | 6 | running, chasing a far-away cursor |
| sleep | 4 | falling asleep (1 frame) + sleeping loop (3) |
| wake | 4 | waking up and stretching |
| jump | 4 | crouch, take-off, airborne, landing; also falling when dropped |
| play | 4 | pawing the ball of yarn |
| follow | 4 | arriving next to the cursor and looking up |
| happy | 4 | petting (purring), feeding |
| carry | 2 | being dragged |

To re-create the assets (for example from a higher-resolution copy of the same
sheet):

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python tools\extract_sprites.py
```

The tool scales its layouts to each sheet's size and removes an opaque white
or black background.

### Limitations (where the sheet had no perfect frame)

No new or different-looking cat frames were drawn. Where the sheet lacked a
pose, the closest existing frames are used:

- **Eating:** there are no eating frames. When fed, the cat sits by the food
  bowl from the Extra panel and plays the *happy/purr* frames, with crunch
  sounds.
- **Petting:** uses the *happy/purr* frames. There is no dedicated
  "being stroked" pose.
- **Falling** after being dropped reuses *jump* frames 2–3 in the air and
  jump frame 4 for the landing.
- **Decorations touching a cat** were erased: the smallest "z" in sleep frame
  4, the heart in happy frame 2 (orange and fluffy sheets) and a small star in
  follow frame 4. All Zzz, hearts, sparkles and "!" are now drawn as separate
  effects.
- **Size:** the sheets draw the cats at different sizes. The frames keep their
  original pixels, and the app scales every cat to the same sitting height
  (`size` in each `manifest.json`).
- **Climbing:** there are no climbing frames, so the cat leaps up to a window with
  its *jump* frames.
- **Black-background sheets:** the tuxedo's black fur and the background are
  separated by brightness, so a few edge pixels of very dark fur can be
  slightly see-through.
- **Carry frames** include the white glove hand from the artwork. It was kept
  because it is part of the "being dragged" drawing, and the hand sits under
  the mouse pointer while you drag.
- **Facing left:** all frames face right on the sheet. Walking or running left
  shows a mirrored copy, which is an exact flip, not a distortion.
- The artwork is pixel *style* (not a strict pixel grid) with slight image
  compression. It is drawn with smooth scaling, which keeps the shape exact but
  is slightly soft.
- **Sounds** are synthesized by the app (meow, mew, purr, crunch, chirp, hop),
  because no sound files were supplied. Volume has three levels.

---

## Project structure

```
main.py                    entry point, logging, last-resort error dialog
desktop_cat/
  app.py                   controller: timer loop, screens, drag, commands
  behavior.py              the cat's brain: state machine (no Qt, unit tested)
  personality.py           what makes each cat different
  friendship.py            names and friendship (same rules on every device)
  surroundings.py          window edges, full-screen apps, idle time
  updates.py               "is there a newer version?"
  animation.py             frame sequences and timings
  cat_window.py            transparent, frameless, always-on-top window + mouse
  sprites.py               loads frames/props, caches scaled pixmaps
  effects.py               hearts, sparkles, Zzz, "mew!"
  menus.py                 right-click menu and system tray
  picker.py                "Choose your cat" window
  shortcuts.py             Desktop/Start-menu shortcut (Windows, one-click on/off)
  sound.py                 synthesized sounds (winsound / afplay / paplay)
  settings.py              JSON settings with validation
  paths.py                 asset/settings/log locations (works in the .exe too)
  logging_setup.py         rotating log file and crash logging
assets/                    processed sprites, props, icons (generated), used by all versions
android/                   the Android app (Kotlin)
ios/                       the iPhone app, widgets and stickers (Swift)
tools/extract_sprites.py   sprite sheet slicer
tools/make_ios_assets.py   iPhone icon and Messages stickers
tools/make_demo.py         renders the demo videos/GIF (needs ffmpeg)
tests/                     unit and headless Qt smoke tests
run.bat, run.sh            start from source (Windows / Mac and Linux)
build.bat                  build the Windows exe
cat_sprite_sheet.png       grey tabby sheet
sheets/                    orange, tuxedo, siamese, fluffy sheets
logo.png                   cat-face logo (app, tray and exe icon)
```

### Performance

One timer drives everything. It runs at about 30 fps only while the cat moves
or effects are on screen, and drops to 10 fps when the cat is still. The window
repaints only when the frame changes, scaled frames are cached, and hiding the
cat stops the timer completely. Measured on a 1920×1080 laptop at 125% scaling:
about **2% of one CPU core** while walking, 3% while sleeping (the drifting Zzz)
and under 1% while sitting, with about **120 MB RAM**.

### Tests

```powershell
.venv\Scripts\python -m unittest discover -s tests -t .
```

(Mac/Linux: `.venv/bin/python -m unittest discover -s tests -t .`) GitHub
Actions runs them on Windows and macOS for every push.

These cover the behaviour state machine (including an hour of simulated
wandering that stays on screen), climbing, riding and falling off windows, drag and drop, cursor chasing, sleep and
feed, every cat's assets, the cat picker, shortcuts, settings validation,
sound generation, and a headless run of the full app switching through all
five cats.

---

## Troubleshooting

- **No tray icon:** check the hidden-icons arrow (`^`) next to the clock. You
  can drag the icon onto the taskbar to keep it visible.
- **The cat disappeared:** use **Bring cat back to screen** in the tray menu.
  This can happen after unplugging a monitor, although the cat moves itself
  back automatically when a screen is removed.
- **Starting the app turned the cat off:** that's the on/off switch. Starting
  it while it's running turns it off. Start it once more to turn it back on.
- **The cat vanishes during a full-screen game or video:** that is intended. It
  comes back when you leave full screen. Switch it off with **More → Hide during
  full-screen apps**.
- **The cat never climbs:** check that **Walk around** and **Climb windows by
  itself** are on, and that a window is open that isn't maximised.
- **Mac: the cat isn't shown over a full-screen app:** full-screen apps get their
  own Space on macOS; the cat stays on your normal desktop.
- **Mac: "DesktopCat can't be opened":** see step 3 of the Mac download steps
  (Privacy & Security → Open Anyway).
- **Anything else:** run `run.bat --debug` (or `./run.sh --debug`) and look at the log file (tray
  menu → Open log folder).

---

## License

[MIT](LICENSE): free to use, modify and share, with credit.
