from dataclasses import dataclass
from pathlib import Path


# Stores one app's display name, executable path, and icon file path.
@dataclass(frozen=True)
class QuickAppEntry:
    name: str
    executable_path: Path
    icon_path: Path


# Add QuickAppEntry records here; launcher changes take effect after restart.
QUICK_APPS: tuple[QuickAppEntry, ...] = (
    # QuickAppEntry(
    #     name="Application name",
    #     executable_path=Path(r"C:\Path\To\Application.exe"),
    #     icon_path=Path(r"C:\Path\To\Application.ico"),
    # ),
    QuickAppEntry(
        name="Helium",
        executable_path=Path(r"C:\\Users\\RS\\AppData\\Local\\imput\\Helium\\Application\\chrome.exe"),
        icon_path=Path(r"C:\Users\RS\AppData\Local\imput\Helium\Application\0.22.7.1\VisualElements\\Logo.png"),
    ),
)
