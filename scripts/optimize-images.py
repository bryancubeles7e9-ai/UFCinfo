#!/usr/bin/env python3
"""Creates a lighter WebP copy next to every local PNG/JPG photo, and small thumbnails of the fighter photos.

The server sends the WebP copy to browsers that accept it and the original to the rest,
so the data files keep pointing at the original names. The thumbnails (assets/images/thumbs/, 240 px wide) are
for the places that show a fighter small: the catalogue list, the home blocks, Mi esquina, Pick'em and Fight Lab
(assets/js/photo-thumb.js picks them). Run it after adding photos:
    python3 scripts/optimize-images.py
Requires Pillow (pip install pillow). Existing, up-to-date copies are skipped.
"""
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "assets/images"
MAX_SIDE = 900  # Enough for the largest place a photo is shown, on high-density screens.
THUMBS = IMAGES / "thumbs"
THUMB_FOLDERS = ("fighters", "fighter-variants")
THUMB_WIDTH = 240  # The small places show a photo at 50–100 CSS px wide: sharp on 2.5x phone screens.


def optimize(source):
    target = source.with_suffix(".webp")
    if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
        return None
    with Image.open(source) as image:
        image.load()
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        image.save(target, "WEBP", quality=80, method=6)
    if target.stat().st_size >= source.stat().st_size:
        target.unlink()  # Not worth it: keep serving the original.
        return None
    return source.stat().st_size, target.stat().st_size


def thumbnail_sources():
    """One source per photo name: the original when there is one, else its WebP (some photos only exist as WebP)."""
    sources = {}
    for folder in THUMB_FOLDERS:
        for source in sorted((IMAGES / folder).glob("*")):
            if source.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and source.is_file():
                key = (folder, source.stem)
                if key not in sources or sources[key].suffix.lower() == ".webp":
                    sources[key] = source
    return sources


def make_thumbnail(source, target):
    if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image.load()
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
        if image.width > THUMB_WIDTH:
            image = image.resize((THUMB_WIDTH, round(image.height * THUMB_WIDTH / image.width)), Image.LANCZOS)
        # The photos are cut-outs: a lighter transparency layer saves a fifth of the size with no visible change.
        image.save(target, "WEBP", quality=74, alpha_quality=60, method=4)
    return True


def update_thumbnails():
    sources = thumbnail_sources()
    made = sum(make_thumbnail(source, THUMBS / folder / f"{stem}.webp") for (folder, stem), source in sources.items())
    # Remove thumbnails whose photo is gone.
    wanted = {THUMBS / folder / f"{stem}.webp" for folder, stem in sources}
    removed = 0
    for old in THUMBS.glob("*/*.webp"):
        if old not in wanted:
            old.unlink()
            removed += 1
    return made, removed


def main():
    before = after = count = 0
    for source in sorted(IMAGES.rglob("*")):
        # Brand images (app icons, share card) keep their format: manifests and link previews declare it.
        if source.suffix.lower() in {".png", ".jpg", ".jpeg"} and source.is_file() and not {"brand", "thumbs"} & set(source.parts):
            sizes = optimize(source)
            if sizes:
                before, after, count = before + sizes[0], after + sizes[1], count + 1
    print(f"{count} copias WebP nuevas: {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB")
    made, removed = update_thumbnails()
    print(f"Miniaturas de luchadores: {made} nuevas, {removed} retiradas")


if __name__ == "__main__":
    sys.exit(main())
