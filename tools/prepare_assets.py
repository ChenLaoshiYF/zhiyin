"""Prepare the photographic surfaces and render a Windows icon from the logo."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import QPainter
from PySide6.QtCore import Qt

ASSETS = Path(__file__).resolve().parents[1] / "zhiyin" / "assets"
SCENES = {
    "home": "px_12361273", "captions": "px_7445218", "records": "px_12336336",
    "search": "volcano_coast", "settings": "altai_mist", "hero": "px_8784370",
}
PATHS = {
    "wave": '<path d="M3 12h3l2-6 3 12 3-12 2 6h5"/>',
    "captions": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M6 11h5m3 0h4M6 15h3m3 0h6"/>',
    "records": '<path d="M3 5h4v14H3zm7 0h4v14h-4zm6 1 3-1 3 13-3 1z"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.4 15.4 5 5"/>',
    "person": '<circle cx="12" cy="12" r="9"/><path d="M7 19c.5-3 2.2-4.5 5-4.5s4.5 1.5 5 4.5"/><circle cx="12" cy="10" r="2.4"/>',
    "audio": '<path d="M3 10h4l5-4v12l-5-4H3zM15 9q4 3 0 6m3-9q7 6 0 12"/>',
    "file": '<path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8m-8 4h6"/>',
    "folder": '<path d="M3 6h7l2 2h9v11H3z"/>',
    "sliders": '<path d="M3 6h18m-18 6h18m-18 6h18M8 3v6m8 0v6m-8 0v6"/>',
    "arrow": '<path d="M4 12h15m-6-6 6 6-6 6"/>',
    "back": '<path d="M20 12H5m6-6-6 6 6 6"/>',
    "play": '<path d="m8 5 11 7-11 7z"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="1.4"/>',
    "pause": '<path d="M8 5v14m8-14v14"/>',
    "pin": '<path d="M8 4h8l-1 6 3 4v2H6v-2l3-4zM12 16v5"/>',
    "check": '<path d="m5 12 5 5L20 7"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V4H4v12h4"/>',
}


def photos(source):
    index = json.loads((source / "photography.json").read_text(encoding="utf-8"))
    credits = {item["id"]: item for item in index["scenes"]}
    selected = []
    for name, key in SCENES.items():
        photo = Image.open(source / "scenery" / key / "photo.webp").convert("RGB")
        if name == "hero":
            photo = ImageOps.fit(photo, (1520, 600), centering=(0.52, 0.255))
            overlay = Image.new("RGBA", photo.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)
            for x in range(photo.width):
                draw.line((x, 0, x, photo.height), fill=(7, 38, 54, 215 - int(138 * x / photo.width)))
            photo = Image.alpha_composite(photo.convert("RGBA"), overlay).convert("RGB")
        else:
            photo.thumbnail((1620, 1450))
            photo = ImageEnhance.Color(photo).enhance(0.75)
            photo.filter(ImageFilter.GaussianBlur(radius=26)).save(ASSETS / f"{name}-soft.jpg", quality=84)
        photo.save(ASSETS / f"{name}.jpg", quality=88, optimize=True)
        selected.append({"asset": name, **credits[key]})
    (ASSETS / "photography.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")


def draw_icons():
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name, paths in PATHS.items():
        for suffix, color in (("", "#27534e"), ("-light", "#f5f8f2")):
            content = (
                '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
                f'<g fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" '
                f'stroke-linejoin="round">{paths}</g></svg>'
            )
            (ASSETS / f"{name}{suffix}.svg").write_text(content, encoding="utf-8")
    image = QImage(512, 512, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    QSvgRenderer(str(ASSETS / "logo.svg")).render(painter)
    painter.end()
    image.save(str(ASSETS / "logo.png"))
    Image.open(ASSETS / "logo.png").save(
        ASSETS / "logo.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("slovo_assets", type=Path, nargs="?")
    args = parser.parse_args()
    draw_icons()
    if args.slovo_assets:
        photos(args.slovo_assets)
