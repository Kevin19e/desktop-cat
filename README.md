# Desktop Cat

A small pixel cat that lives on your Windows desktop. It walks and runs along
the taskbar, sits, looks around, plays with a ball of yarn, naps, follows your
mouse if you want it to, and purrs when you pet it.

**Five cats to choose from:** Grey Tabby, Orange Tabby, Tuxedo, Siamese and
Fluffy Grey. A picker opens when you start the app.

![The five cats](docs/cats.png)

Built with Python and PySide6 (Qt). All artwork comes from the sprite sheets in
this repo.

![Desktop Cat demo](docs/demo.gif)

🎬 **Full "how to use" video:** download `desktop-cat-demo.mp4` (or the vertical
`desktop-cat-demo-vertical.mp4` for phones) from the
[latest release](../../releases/latest).

---

## Download and play (no Python needed)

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
> installation, no admin rights and no internet, and it only writes its
> settings and log to `%APPDATA%\DesktopCat`.

To remove it, turn it off and delete the folder (and optionally
`%APPDATA%\DesktopCat`).

---

## Running from source

### Option 1: run.bat (easiest)

1. Install **Python 3.10 or newer** from <https://www.python.org/downloads/>.
   During setup, tick **"Add python.exe to PATH"**.
2. Double-click **`run.bat`**.

The first start creates a private environment in `.venv` and downloads PySide6
(about 70 MB, needs internet once). Later starts are instant. The cat appears
above the taskbar, and a cat icon appears in the system tray (you may have to
click the `^` arrow next to the clock to see it).

### Option 2: manually

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\pythonw main.py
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

To start the cat with Windows, press `Win+R`, type `shell:startup`, and put a
shortcut to `run.bat` or `DesktopCat.exe` in that folder.

---

## How to play

| Action | What happens |
|---|---|
| **Left-click** the cat | Pet it: it purrs with hearts |
| **Drag** the cat | It is picked up by the scruff, and falls back to the taskbar when you let go. A quick fling throws it a little |
| **Right-click** the cat | Interaction menu |
| Right-click → **Change cat…** | Switch to another of the five cats |
| Tray icon **left-click** | Show / hide the cat |
| Tray icon **right-click** | Tray menu |

**Right-click menu:** Pet, Feed, Play with yarn, Jump, Sit, Go to sleep / Wake
up, Change cat…, Follow cursor, Wander around, Stay on the taskbar (gravity), Animation
speed, Cat size, Sound, Create shortcut (one-click on/off), Hide cat, Exit.

**Tray menu:** Show/Hide cat, Sleep/Wake, Pet, Feed, Play, Change cat…,
Follow cursor, Wander around, Gravity, Animation speed (0.5x–2x), Cat size
(0.75x–2x), Sound (on/off, volume, test), Create shortcut, Bring cat back to
screen, Open log folder, Exit.

**On its own** the cat idles (breathing and blinking), sits, looks around,
walks or runs to random spots, plays with yarn and does little hops. It gets
sleepy over time, curls up for a nap with floating Zzz, then wakes up with a
stretch. Feeding, petting or playing with a sleeping cat wakes it first.

**Follow cursor:** the cat walks (or runs, if you're far away) toward the mouse
pointer, then sits beside it looking up. It stops next to the pointer, never on
top of it, so it doesn't block your clicks.

**Gravity off:** the cat stays wherever you drop it, and when following the
cursor it walks to it anywhere on screen.

The cat never takes keyboard focus. Clicks on the transparent area around it
pass through to the window underneath, so it doesn't get in the way of your
work.

---

## Settings and logs

Settings (including the cat's last position) are saved automatically to
`%APPDATA%\DesktopCat\settings.json`. Delete that file, or start with
`--reset`, to go back to defaults.

Logs are written to `%APPDATA%\DesktopCat\logs\desktop_cat.log` (rotating,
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
   narrowest column between them.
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
- **Size:** each cat is shown at its sheet's own pixel size (no resampling),
  so the four newer cats are about 15% bigger than the grey tabby. Use
  **Cat size** to adjust.
- **Black-background sheets:** the tuxedo's black fur and the background are
  separated by brightness, so a few edge pixels of very dark fur can be
  slightly see-through.
- **Carry frames** include the white glove hand from the artwork. It was kept
  because it is part of the "being dragged" drawing, and the hand sits under
  the mouse pointer while you drag.
- **Facing left:** all frames face right on the sheet. Walking or running left
  shows a mirrored copy, which is an exact flip, not a distortion.
- The artwork is pixel *style* (not a strict pixel grid) with slight image
  compression. At "Normal" size on 100%/200% displays it is drawn pixel for
  pixel. Other sizes and scaling factors use smooth scaling, which keeps the
  shape exact but is slightly soft.
- **Sounds** are synthesized by the app (meow, purr, crunch, chirp, hop),
  because no sound files were supplied. Volume has three levels.

---

## Project structure

```
main.py                    entry point, logging, last-resort error dialog
desktop_cat/
  app.py                   controller: timer loop, screens, drag, commands
  behavior.py              the cat's brain: state machine (no Qt, unit tested)
  animation.py             frame sequences and timings
  cat_window.py            transparent, frameless, always-on-top window + mouse
  sprites.py               loads frames/props, caches scaled pixmaps
  effects.py               hearts, sparkles, Zzz, "!"
  menus.py                 right-click menu and system tray
  picker.py                "Choose your cat" window
  shortcuts.py             Desktop/Start-menu shortcut (for one-click on/off)
  sound.py                 synthesized sounds, played on a background thread
  settings.py              JSON settings with validation
  paths.py                 asset/settings/log locations (works in the .exe too)
  logging_setup.py         rotating log file and crash logging
assets/                    processed sprites, props, icons (generated)
tools/extract_sprites.py   sprite sheet slicer
tools/make_demo.py         renders the demo videos/GIF (needs ffmpeg)
tests/                     unit and headless Qt smoke tests
cat_sprite_sheet.png       grey tabby sheet
sheets/                    orange, tuxedo, siamese, fluffy sheets
logo.png                   cat-face logo (app, tray and exe icon)
```

### Performance

One timer drives everything. It runs at about 30 fps only while the cat moves
or effects are on screen, and drops to 10 fps when the cat is still. The window
repaints only when the frame changes, scaled frames are cached, and hiding the
cat stops the timer completely. Measured on a 1920×1080 laptop at 125% scaling:
about **80 MB RAM** and about **2% of one CPU core** while walking.

### Tests

```powershell
.venv\Scripts\python -m unittest discover -s tests -t .
```

These cover the behaviour state machine (including an hour of simulated
wandering that stays on screen), drag and drop, cursor chasing, sleep and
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
- **The cat hides behind a full-screen game or video:** that is intended. The
  cat stays above normal windows and taskbar-level windows, and comes back to
  the top every few seconds.
- **Anything else:** run `run.bat --debug` and look at the log file (tray
  menu → Open log folder).

---

## License

[MIT](LICENSE): free to use, modify and share, with credit.
