"""Builds the standalone "coming soon" site for the new domain (Render static site "cageinfo").

Output: coming-soon-site/ with index.html, robots.txt and only the assets the page uses.
Settings (environment variables of the static site):
  SITE_URL   where the "enter the web" button goes (default https://ufcinfo.onrender.com/)
  LAUNCH_AT  countdown target, e.g. "2027-02-01 20:00" (Spanish time unless it carries its own offset)
"""
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "coming-soon-site"


def launch_time():
    text = os.environ.get("LAUNCH_AT", "").strip()
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return ""
    if moment.tzinfo is None:
        try:
            from zoneinfo import ZoneInfo
            moment = moment.replace(tzinfo=ZoneInfo("Europe/Madrid"))
        except Exception:   # No time zone database on the machine: winter time in Spain.
            moment = moment.replace(tzinfo=timezone(timedelta(hours=1)))
    return moment.isoformat()


def copy(relative):
    target = OUT / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / relative, target)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir()
    site = os.environ.get("SITE_URL", "").strip() or "https://ufcinfo.onrender.com/"
    page = (ROOT / "coming-soon.html").read_text()
    page = page.replace("{{SITE}}", escape(site.rstrip("/") + "/", quote=True)).replace("{{LAUNCH}}", launch_time())
    (OUT / "index.html").write_text(page)
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n")
    for asset in re.findall(r'(?:href|src)="/(assets/[^"]+)"', page):
        copy(asset)
        if asset.endswith(".css"):
            for font in re.findall(r"url\(\.\./([^)]+)\)", (ROOT / asset).read_text()):
                copy("assets/" + font)
    print(f"coming-soon-site listo ({sum(1 for p in OUT.rglob('*') if p.is_file())} archivos)")


if __name__ == "__main__":
    main()
