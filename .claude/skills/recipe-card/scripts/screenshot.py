"""Screenshot a recipe card in light and dark mode at phone width, using headless Chrome or Edge.

Usage: python .claude/skills/recipe-card/scripts/screenshot.py recipes/<name>.html [out-dir]
Writes <name>-light.png and <name>-dark.png to out-dir (default: the system temp folder) and prints their paths.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

BROWSERS = [os.environ.get("CHROME", ""), "chrome", "google-chrome", "chromium", "chromium-browser", "msedge",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
browser = next((b for b in BROWSERS if b and (shutil.which(b) or Path(b).is_file())), None)
if not browser:
    sys.exit("No Chrome, Chromium or Edge found. Set CHROME to the browser's path.")

card = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.gettempdir()).resolve()
out.mkdir(parents=True, exist_ok=True)
page = card.read_text(encoding="utf-8")
for theme in ("light", "dark"):
    # the card's CSS honours data-theme, so force it rather than follow the computer's own setting
    tmp = Path(tempfile.mkdtemp())
    (tmp / card.name).write_text(page.replace("<html>", f'<html data-theme="{theme}">', 1), encoding="utf-8")
    # headless Chrome won't make a window narrower than ~512px, so show the card in a phone-width frame
    (tmp / "frame.html").write_text(f'<body style="margin:0;background:#777"><iframe src="{card.name}" '
                                    'style="border:0;width:390px;height:3200px"></iframe>', encoding="utf-8")
    shot = out / f"{card.stem}-{theme}.png"
    subprocess.run([shutil.which(browser) or browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--virtual-time-budget=5000", "--window-size=520,3200", f"--screenshot={shot}",
                    (tmp / "frame.html").as_uri()],
                   capture_output=True, timeout=60)
    print(shot if shot.is_file() else f"FAILED: {shot}")
