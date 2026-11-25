"""Detect, launch, and focus any browser window.

Supports Edge, Chrome, Firefox, Brave, Opera.
Falls back to the system default browser via
webbrowser.open() if no known browser is found.
Old Edge-specific names kept as aliases so existing
callers (scroller.py, app.py) need no changes.
"""

import subprocess
import time
import webbrowser


import pygetwindow as gw


# Keywords matched against window title (lowercase)
BROWSER_TITLES = [
    "edge",
    "microsoft edge",
    "msedge",
    "google chrome",
    "chrome",
    "mozilla firefox",
    "firefox",
    "brave",
    "opera",
]

# Ordered list of browser executables to try
BROWSER_EXECUTABLES = [
    # Edge
    (
        r"C:\Program Files (x86)\Microsoft\Edge"
        r"\Application\msedge.exe"
    ),
    (
        r"C:\Program Files\Microsoft\Edge"
        r"\Application\msedge.exe"
    ),
    "msedge",
    # Chrome
    (
        r"C:\Program Files\Google\Chrome"
        r"\Application\chrome.exe"
    ),
    (
        r"C:\Program Files (x86)\Google\Chrome"
        r"\Application\chrome.exe"
    ),
    "chrome",
    # Firefox
    (
        r"C:\Program Files\Mozilla Firefox\firefox.exe"
    ),
    "firefox",
    # Brave
    (
        r"C:\Program Files\BraveSoftware\Brave-Browser"
        r"\Application\brave.exe"
    ),
    "brave",
]

# Backward-compat alias
EDGE_TITLES = BROWSER_TITLES
EDGE_EXECUTABLES = BROWSER_EXECUTABLES


def find_browser_window() -> object | None:
    """Find the first visible browser window (any browser)."""
    for window in gw.getAllWindows():
        title_lower = (window.title or "").lower()
        if any(kw in title_lower for kw in BROWSER_TITLES):
            if window.visible:
                return window
    return None


def focus_browser_window(window) -> bool:
    """Bring browser window to foreground."""
    try:
        if window.isMinimized:
            window.restore()
            time.sleep(0.5)
        window.activate()
        time.sleep(0.5)
        return True
    except Exception:
        return False


def launch_browser(url: str) -> bool:
    """
    Open URL in a browser.
    1. Try known browser executables in order.
    2. Fall back to system default via webbrowser.open().
    """
    for exe in BROWSER_EXECUTABLES:
        try:
            subprocess.Popen([exe, url], shell=False)
            time.sleep(4)
            return True
        except (FileNotFoundError, OSError):
            continue

    # System default browser (respects user's OS setting)
    try:
        webbrowser.open(url)
        time.sleep(3)
        return True
    except Exception:
        return False


def get_browser_window_region() -> dict | None:
    """
    Return screen coordinates of browser content area.
    Returns {top, left, width, height} or None.
    """
    window = find_browser_window()
    if window is None:
        return None
    return {
        "top": max(0, window.top + 80),
        "left": max(0, window.left),
        "width": max(100, window.width),
        "height": max(100, window.height - 80),
    }


def ensure_browser_ready(url: str) -> bool:
    """
    Ensure a browser is open and focused on url.
    Launches the browser if none is detected.
    Returns True when ready (or optimistically on
    title-detection failure after launch).
    """
    window = find_browser_window()

    if window is None:
        launched = launch_browser(url)
        if not launched:
            return False
        time.sleep(3)
        window = find_browser_window()

    if window is None:
        time.sleep(3)
        window = find_browser_window()

    if window is None:
        # Browser opened but title not matched yet;
        # proceed optimistically so scraping can start.
        return True

    return focus_browser_window(window)


# ==============================================================
# Backward-compatibility aliases (Edge-named → generic)
# ==============================================================
find_edge_window = find_browser_window
focus_edge_window = focus_browser_window
launch_edge = launch_browser
get_edge_window_region = get_browser_window_region
ensure_edge_ready = ensure_browser_ready


def build_linkedin_job_search_url(
    job_titles: list[str],
) -> str:
    """
    Build LinkedIn job search URL for one or more titles.
    Multiple titles are joined with OR operator.
    """
    from urllib.parse import quote_plus

    if not job_titles:
        return "https://www.linkedin.com/jobs/"

    if len(job_titles) == 1:
        query = quote_plus(job_titles[0].strip())
    else:
        combined = " OR ".join(
            f'"{t.strip()}"'
            for t in job_titles
            if t.strip()
        )
        query = quote_plus(combined)

    return (
        "https://www.linkedin.com/jobs/search/"
        f"?keywords={query}"
    )
