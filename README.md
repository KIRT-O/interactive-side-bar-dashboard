# Interactive Side Bar

A compact frameless desktop sidebar built with PySide6, It opens against the
left edge of the primary screen and uses the screen's available height. The
rounded rail starts with page icons only use **the arrow** to reveal their labels.

Select Home, Development, Gaming, or Productivity to show that page's placeholder
panel and select it again to close the panel Drag the top of the rail or page
header to reposition the sidebar; it stays at the size you choose while moving.

**Open Settings** to choose Cyber Cyan, Neon Lime, or Neon Magenta.

Theme palettes are managed in `src/services/ThemeService.py`; the QSS file
contains the shared layout and state styling.

you can move it anywhere, moving it back near the left edge, it will snaps back to that edge.

# Add apps for "quick_app_launcher"
in the file:
```
src/pages/home/quick_app_launcher_apps.py
```
and folow the comments in the function `QUICK_APPS`

Run the application with:

```powershell
uv run main.py
```