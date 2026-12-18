# 🖥️ Interactive Side Bar

A compact, frameless desktop sidebar for **Windows**, built with **PySide6**.
It opens against the left edge of your main screen. It gives you quick tools for
system monitoring, power control and media playback, plus full theme control.

[![Build Windows](https://github.com/KIRT-O/interactive-side-bar-dashboard/actions/workflows/build-windows.yml/badge.svg)](https://github.com/KIRT-O/interactive-side-bar-dashboard/actions/workflows/build-windows.yml)
[![Latest Release](https://img.shields.io/github/v/release/KIRT-O/interactive-side-bar-dashboard?label=Download)](https://github.com/KIRT-O/interactive-side-bar-dashboard/releases/latest)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-blue)
![Python](https://img.shields.io/badge/python-3.13%2B-blue)

---

## 📥 Download and run (no setup needed)

1. Go to the **[Releases page](https://github.com/KIRT-O/interactive-side-bar-dashboard/releases/latest)**.
2. Download **`InteractiveSideBar-Windows.zip`**.
3. Extract the zip to any folder.
4. Run **`InteractiveSideBar.exe`**.

> 💡 The app needs no Python installation. Everything it needs is inside the zip.
>
> ⚠️ If Windows shows a SmartScreen warning, click **More info** → **Run anyway**.
> The app is not code-signed.

---

## 📸 Screenshots

### Home page
The home of the sidebar. Open the live system monitor or the power controls.

![Home page](assets/screenshots/home-page.png)

### Expanded navigation
Click the **arrow** at the top to show the page labels.

![Expanded navigation](assets/screenshots/expanded-navigation.png)

### Settings and themes
Pick one of 9 accent palettes and a surface style. Changes apply to every window.

![Settings page](assets/screenshots/settings-page.png)

### Glassmorphism surface style
A translucent, layered surface style that keeps your accent color.

![Glassmorphism](assets/screenshots/glassmorphism.png)

### Clear Glass surface style
Clear Glass makes the window see-through glass. The desktop behind shows
through the window without blur, so other windows stay visible behind it.
The glass borders use the selected theme color and it has no color wash.
The theme color stays on the buttons, borders and highlights. Pick
Monochrome for white borders. Qt draws the whole look, so moving
and resizing the window stay smooth and the window still appears in
screenshots and screen sharing.

### Hardware Info monitor
Live CPU, GPU, memory, disk, temperature and network readings in one window.
The cards arrange in 1, 2 or 3 columns when you resize the window.

![Hardware Info monitor](assets/screenshots/hardware-monitor.png)

### Power Controls
Shut down, restart, sleep or hibernate. Every action asks you to confirm first.

![Power Controls](assets/screenshots/power-controls.png)

### Widgets
The Widgets page contains the **Media Player** and the **Mini Player**.
Both show and control the media that is playing on your PC (for example, a song
in Spotify or a video in a browser).

The Mini Player is a compact horizontal bar. It has a live audio
visualizer that reacts to the sound from your speakers. You can resize it
between small and medium limits, and pin it on top of other windows.

![Widgets page](assets/screenshots/widgets-page.png)

---

## ✨ Features

- 🧭 **Compact navigation rail** — 6 pages: Home, Development, Gaming, Productivity, Widgets and Settings.
- ↔️ **Collapsible labels** — the rail starts as icons only. Press the arrow to show or hide the labels.
- 📐 **Floating panel** — click a page icon to open its panel. Click the same icon again to close it.
- 🖱️ **Move it anywhere** — drag the top of the rail or the page header. When you drop it near the left edge, it snaps back to the edge.
- 🎨 **9 accent palettes** — Cyber Cyan, Neon Lime, Neon Magenta, Neon Crimson, Cyberpunk, Deep Blue, Deep Purple, Deep Green and Monochrome.
- 🪟 **3 surface styles** — Classic, Glassmorphism and Clear Glass.
- ⚪ **Monochrome theme** — plain white accents and borders for any surface style. It turns off the cursor glow and makes the media bar and monitor gauges white.
- 🌊 **Theme reveal animation** — a new palette spreads out from the control you press into every open window.
- 📊 **Hardware Info** — live CPU, GPU, memory, disk, temperature and network cards with gauges and charts. Resize the window up to your screen size to show all cards.
- ⚡ **Power Controls** — shut down, restart, sleep and hibernate, with a confirmation dialog.
- 🔥 **Streak calendar** — click the days you finish your goal and watch your daily streak grow.
- 📝 **Daily notes** — write a Markdown note for any day. Each note is saved as a `.md` file. Pick a black, white or theme background for each note.
- 🪟 **Floating calendar and notes** — open the calendar or any note as its own movable, resizable window. You can move, resize and keep many note windows open at the same time.
- 🎵 **Media Player** — show the current track or video, with previous / play / pause / next controls and a smooth time bar.
- 🎚️ **Mini Player** — a compact horizontal player with previous / play / pause / next controls and a live equalizer that uses real system audio.
- 📌 **Pin on top** — pin the sidebar and each floating window on top of other windows, even over fullscreen apps.
- 💾 **Remembers your layout** — the sidebar state, floating window sizes and positions, and which windows were open are restored on the next launch.

### Current status

| Page | What it does |
| --- | --- |
| 🏠 Home | Hardware Info and Power Controls tools |
| 💻 Development | Placeholder page (tools coming later) |
| 🎮 Gaming | Placeholder page (dashboard coming later) |
| 📄 Productivity | Streak calendar and daily Markdown notes |
| 🧩 Widgets | Media Player and Mini Media Player |
| ⚙️ Settings | Accent palette and surface style |

---

## 🎮 How to use it

| Action | How |
| --- | --- |
| Show page labels | Click the **arrow** at the top of the rail |
| Open a page | Click its icon on the rail |
| Close a page | Click its icon again |
| Move the sidebar | Drag the top of the rail or the page header |
| Snap to left edge | Drag the sidebar near the left edge and release |
| Open Hardware Info | Home → **Hardware Info** → **OPEN MONITOR** |
| Open Power Controls | Home → **Power Controls** → **OPEN CONTROLS** |
| Open Media Player | Widgets → **Media Player** → **OPEN PLAYER** |
| Open Mini Player | Widgets → **Mini Player** → **OPEN MINI** |
| Pin a window on top | Click the **pin** button in the sidebar header or a floating window header |
| Resize a floating window | Drag its edge or corner up to the size of your screen |
| Mark a day | Productivity → click a day on the calendar |
| Open the floating calendar | Productivity → **Open calendar** |
| Open the notes shown on the page as floating windows | Productivity → **Open notes** |
| Add a note | Productivity → **Add today's note**, or right-click a day → **Add note** |
| Preview a note | Productivity → **Preview** on the note card |
| Change a note background | Productivity → **Theme ▾** on the note card → pick **Theme**, **Black** or **White** |
| Show or delete a note | Right-click a day on the calendar → **Show note** shows the note in the sidebar and opens its floating window, **Delete note** removes it |
| Move or resize a floating window | Drag its header to move it. Drag an edge or corner to resize it. Press **Esc** or **×** to close it. |
| Change theme | Settings → choose an accent palette |
| Change surface style | Settings → choose **Classic**, **Glassmorphism** or **Clear Glass** |

> ℹ️ Power Controls, GPU readings and Media Player use Windows features. The app
> is made for Windows only.

---

## 💾 Where your data is saved

The app keeps your data on your PC, not in the project folder:

- **Theme and surface style** — Windows registry, under `InteractiveSideBar`.
- **Window layout** — Windows registry, under `InteractiveSideBar`. The app remembers the sidebar state, floating window positions and sizes, pin state, and which windows were open.
- **Streak and notes** — `%APPDATA%\InteractiveSideBar\InteractiveSideBar\productivity\`
  - `streak.json` — your marked days and streak title.
  - `notes\YYYY-MM-DD.md` — one Markdown note for each day.
  - `notes\backgrounds.json` — the background choice for each note.

Copy this folder to keep a backup of your streak and notes.

---

## 📦 Build a Windows executable

The project includes a GitHub Actions workflow that builds the app and packages
it as a zip file for you.

---

## 🗂️ Project structure

```text
interactive_side_bar/
│
├── </> main.py                       # starts the program
├── ⚙️ pysidedeploy.spec             # build settings for the Windows .exe
├── 📄 pyproject.toml                # project info and Python packages
├── 📖 README.md                     # this file
│
├── 📁 src/                          # all the source code of the app
│   ├── 📁 app/                      # creates the main window and runs it
│   ├── 📁 components/               # reusable UI parts (sidebar, buttons, tiles)
│   ├── 📁 pages/                    # one folder for each page (Home, Widgets, Settings...)
│   ├── 📁 services/                 # logic for themes, system data, power and media
│   └── 📁 style/                    # QSS files that set the look of the UI
│
├── 📁 assets/                       # files used by the app and the README
│   └── 📁 screenshots/              # images used in this README
│
└── 📁 .github/                      # GitHub settings
    └── 📁 workflows/                # build and release scripts
        └── build-windows.yml         # builds the .exe and publishes releases
```

---

## 🎨 Add your own theme

Open `src/services/ThemeService.py` and add an entry to `_THEMES`:

```python
"sunset": {
    "label": "Sunset Orange",
    "accent": "#FF7A45",
    "selected": "#4A2A1C",
    "hover": "#382016",
},
```

Then add a radio indicator rule in the `theme_indicators` loop if you want a
custom color ring in Settings. The new theme appears in Settings automatically.


## 🛠️ Run from source

### Requirements

- Windows 10 or Windows 11
- [Python 3.13+](https://www.python.org/downloads/)
- [uv](https://docs.astral.sh/uv/)

### Steps

```powershell
# 1. Clone the project
git clone https://github.com/KIRT-O/interactive-side-bar-dashboard.git
cd interactive-side-bar-dashboard

# 2. Install dependencies
uv sync

# 3. Start the app
uv run main.py
```

---

## 📄 License

See [LICENSE](LICENSE).
