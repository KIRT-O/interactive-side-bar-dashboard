# Interactive Side Bar

A compact, frameless desktop sidebar built with PySide6. It opens against the
left edge of the primary screen and uses the screen's available height. The
rounded rail starts with page icons only; use the arrow to reveal their labels.
Select Home, Development, Gaming, or Productivity to show that page's placeholder
panel, and select it again to close the panel. Drag the top of the rail or page
header to reposition the sidebar; it stays at the size you choose while moving.
Open Settings to choose Cyber Cyan, Neon Lime, or Neon Magenta. The sidebar uses
one translucent dark surface with a single neon divider before page content.
The desktop may show through the fixed-opacity surface; Qt stylesheet opacity
does not blur the desktop. A subtle, theme-colored spotlight follows the pointer
and disappears when it leaves the sidebar.
Theme palettes are managed in `src/services/ThemeService.py`; the QSS file
contains the shared layout and state styling.
Resize it from any edge or corner; content outside the resized window is clipped.
The 48px rail cannot be resized out of view, and height cannot be reduced below
half the screen. Maximum width is 15% above the current layout width. Releasing
near the left edge snaps it back to that edge.

Run the application with:

```powershell
uv run main.py
```