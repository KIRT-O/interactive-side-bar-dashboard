# Interactive Side Bar

A compact frameless desktop sidebar built with PySide6, It opens against the
left edge of the primary screen and uses the screen's available height. The
rounded rail starts with page icons only use **the arrow** to reveal their labels.

Select Home, Development, Gaming, or Productivity to show that page's placeholder
panel and select it again to close the panel Drag the top of the rail or page
header to reposition the sidebar; it stays at the size you choose while moving.

**Open Settings** to choose Cyber Cyan, Neon Lime, Neon Magenta, Neon
Crimson, Cyberpunk, or one of the Deep palettes. A new palette spreads out
from the option you press into every open window.

Theme palettes are managed in `src/services/ThemeService.py`; the QSS file
contains the shared layout and state styling.

you can move it anywhere, moving it back near the left edge, it will snaps back to that edge.

Run the application with:

```powershell
uv run main.py
```