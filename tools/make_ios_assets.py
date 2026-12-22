"""Makes the iPhone icon and the Messages stickers from assets/ and logo.png.

    python tools/make_ios_assets.py
"""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CATS = ROOT / "assets" / "cats"
IOS = ROOT / "ios"
INFO = {"info": {"author": "xcode", "version": 1}}
STICKER = 408                     # Apple's "regular" size
MOVING = 320                      # smaller, because a sticker may be at most 500 KB
PINK = (255, 204, 204)            # same as the Android icon

# name, sheet, frames, milliseconds per frame, words for VoiceOver
STICKERS = [
    ("hello", "sit", [0], [0], "sitting"),
    ("purr", "happy", [0, 1, 2, 3, 2, 1], [400, 350, 350, 500, 350, 350], "purring"),
    ("sleep", "sleep", [1, 2, 3, 2], [900, 900, 1100, 900], "sleeping"),
    ("play", "play", [0, 1, 2, 3], [220, 220, 220, 300], "playing"),
    ("run", "run", [0, 1, 2, 3, 4, 5], [80] * 6, "running"),
    ("caught", "carry", [0, 1], [450, 450], "being carried"),
]


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def on_card(logo: Image.Image, width: int, height: int, part: float) -> Image.Image:
    side = round(min(width, height) * part)
    card = Image.new("RGB", (width, height), PINK)        # Apple wants icons without transparency
    face = logo.resize((side, side), Image.LANCZOS)
    card.paste(face, ((width - side) // 2, (height - side) // 2), face)
    return card


def sticker(cat: str, sheet: str, frames: list[int], ms: list[int], path: Path) -> None:
    images = [Image.open(CATS / cat / f"{sheet}_{i}.png").convert("RGBA") for i in frames]
    boxes = [i.getbbox() for i in images]
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    side = STICKER if len(frames) == 1 else MOVING
    scale = min((side - 16) / (box[2] - box[0]), (side - 16) / (box[3] - box[1]))
    size = (round((box[2] - box[0]) * scale), round((box[3] - box[1]) * scale))
    cards = []
    for image in images:
        card = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        card.paste(image.crop(box).resize(size, Image.LANCZOS), ((side - size[0]) // 2, (side - size[1]) // 2))
        if len(frames) > 1:                                # slightly fewer colours: a third of the size
            card = card.point(lambda v: v & 0xF8 | v >> 5)
        cards.append(card)
    path.parent.mkdir(parents=True, exist_ok=True)
    if len(cards) == 1:
        cards[0].save(path, optimize=True)
    else:
        cards[0].save(path, save_all=True, append_images=cards[1:], duration=ms, loop=0, disposal=1, blend=0, optimize=True)
    assert path.stat().st_size < 500_000, f"{path} is too big for a sticker"


def main() -> None:
    logo = Image.open(ROOT / "logo.png").convert("RGBA")

    app = IOS / "App" / "Assets.xcassets"
    write(app / "Contents.json", INFO)
    on_card(logo, 1024, 1024, 0.74).save(ensure(app / "AppIcon.appiconset") / "icon.png")
    write(app / "AppIcon.appiconset" / "Contents.json",
          {"images": [{"filename": "icon.png", "idiom": "universal", "platform": "ios", "size": "1024x1024"}], **INFO})
    night = {"color-space": "srgb", "components": {"red": "0x1C", "green": "0x18", "blue": "0x29", "alpha": "1.000"}}
    write(app / "Night.colorset" / "Contents.json", {"colors": [{"idiom": "universal", "color": night}], **INFO})

    pack = IOS / "Stickers" / "Stickers.xcassets"
    write(pack / "Contents.json", INFO)
    icons = []
    for idiom, w, h, scales, platform in [
        ("iphone", 29, 29, (2, 3), None), ("iphone", 60, 45, (2, 3), None),
        ("ipad", 29, 29, (2,), None), ("ipad", 67, 50, (2,), None), ("ipad", 74, 55, (2,), None),
        ("ios-marketing", 1024, 1024, (1,), None),
        ("universal", 27, 20, (2, 3), "ios"), ("universal", 32, 24, (2, 3), "ios"),
        ("ios-marketing", 1024, 768, (1,), "ios"),
    ]:
        for scale in scales:
            name = f"{idiom}-{w}x{h}@{scale}x.png"
            on_card(logo, w * scale, h * scale, 0.8).save(ensure(pack / "iMessage App Icon.stickersiconset") / name)
            icons.append({"filename": name, "idiom": idiom, "size": f"{w}x{h}", "scale": f"{scale}x",
                          **({"platform": platform} if platform else {})})
    write(pack / "iMessage App Icon.stickersiconset" / "Contents.json", {"images": icons, **INFO})

    folder = pack / "Sticker Pack.stickerpack"
    names = []
    for name, sheet, frames, ms, words in STICKERS:
        for cat in json.loads((CATS / "skins.json").read_text(encoding="utf-8")):
            file = f"{cat['id']}-{name}"
            sticker(cat["id"], sheet, frames, ms, folder / f"{file}.sticker" / f"{file}.png")
            write(folder / f"{file}.sticker" / "Contents.json",
                  {**INFO, "properties": {"filename": f"{file}.png", "accessibility-label": f"{cat['name']} {words}"}})
            names.append({"filename": f"{file}.sticker"})
    write(folder / "Contents.json", {**INFO, "properties": {"grid-size": "regular"}, "stickers": names})
    print(len(names), "stickers")


def ensure(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    return folder


if __name__ == "__main__":
    main()
