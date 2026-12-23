"""Slice the cat sprite sheets into clean, transparent, uniformly sized frames.

This is a one-off asset pipeline (it needs Pillow, NumPy and SciPy, which the
app itself does NOT need).  Run it from the project root:

    python tools/extract_sprites.py

Sheets (see ``SKINS``)
----------------------
* ``cat_sprite_sheet.png``  grey tabby, transparent background, 1500x750
* ``sheets/*.png``          orange, tuxedo, siamese, fluffy: black background,
                            1774x887, all sharing one layout

How it works
------------
1. Background: transparent sheets are used as they are.  Black sheets get a
   matte: near-black pixels connected to the image border become transparent;
   dark fur inside a cat stays solid; the 2 px blended edge gets partial alpha
   (colour un-premultiplied, so no dark fringe).  A sheet with an opaque white
   background gets the same treatment for white.
2. Labels (detected pill positions), their glow and the "Extra" panel are
   blanked; decorations that touch a cat are erased by small rectangles.
3. Pixels with alpha >= ``SOLID_ALPHA`` are grouped into connected shapes.
   Small shapes (zzz, hearts, "!!", cursor, speed lines) are ignored; the big
   ones are cats, assigned to an animation by where they sit on the sheet and
   checked against the expected frame count.
4. Each frame keeps a 1 px soft edge and is pasted 1:1 (no resampling) into one
   canvas per cat: centred on the body, standing on the animation's ground line
   (run and jump keep their drawn bounce).
5. Props (food bowl, heart, sparkle, ...) come from the tabby sheet's "Extra"
   panel and are shared by all cats.

Outputs: ``assets/cats/<id>/`` (frames + manifest.json), ``assets/cats/skins.json``,
``assets/props/``, ``assets/icons/`` and previews in ``docs/``.
"""

from __future__ import annotations

import json
import shutil
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

SOLID_ALPHA = 100      # alpha that counts as "part of a shape"
MARGIN = 4             # px of empty space kept around each canvas
EIGHT = np.ones((3, 3), dtype=bool)
Box = tuple[int, int, int, int]  # y0, y1, x0, x1


@dataclass
class Layout:
    ref_width: int
    background: str                                   # "alpha" or "black"
    # name -> ((y range of cat centres), (x range of cat centres), expected frames)
    animations: dict[str, tuple[tuple[int, int], tuple[int, int], int]]
    min_cat_area: int = 2000
    min_cat_height: int = 50
    carry_box: Box | None = None     # segment carry frames separately inside this box
    labels: list[Box] = field(default_factory=list)   # pills to blank (+ glow below)
    blank: list[Box] = field(default_factory=list)    # whole areas to blank
    erase: list[Box] = field(default_factory=list)    # decorations touching a cat
    erase_pink: list[Box] = field(default_factory=list)  # pink hearts touching a cat (colour-only)
    solid: list[Box] = field(default_factory=list)    # black fur the background leaks into

    def scaled(self, k: float) -> "Layout":
        if abs(k - 1.0) < 1e-3:
            return self
        sc = lambda b: tuple(int(round(v * k)) for v in b)  # noqa: E731
        return Layout(
            ref_width=int(self.ref_width * k), background=self.background,
            animations={n: (sc(y), sc(x), c) for n, (y, x, c) in self.animations.items()},
            min_cat_area=int(self.min_cat_area * k * k), min_cat_height=int(self.min_cat_height * k),
            carry_box=sc(self.carry_box) if self.carry_box else None,
            labels=[sc(b) for b in self.labels], blank=[sc(b) for b in self.blank],
            erase=[sc(b) for b in self.erase], erase_pink=[sc(b) for b in self.erase_pink],
            solid=[sc(b) for b in self.solid])


TABBY_LAYOUT = Layout(
    ref_width=1500, background="alpha",
    animations={
        "idle":        ((40, 170),  (0, 520),     4),
        "sit":         ((40, 170),  (520, 940),   3),
        "look_around": ((40, 170),  (940, 1500),  4),
        "walk":        ((195, 300), (0, 720),     6),
        "run":         ((195, 300), (720, 1500),  6),
        "sleep":       ((320, 435), (0, 600),     4),
        "wake":        ((320, 435), (600, 1220),  4),
        "jump":        ((450, 570), (0, 590),     4),
        "play":        ((450, 570), (590, 1225),  4),
        "follow":      ((610, 740), (0, 450),     4),
        "happy":       ((610, 740), (760, 1225),  4),
        "carry":       ((610, 745), (455, 760),   2),
    },
    # the "Carry" label pill touches the hand: segment below the label
    carry_box=(614, 745, 455, 760),
    erase=[(348, 365, 495, 511)],          # smallest "z" touching sleep frame 4
)

# Shared by the four 1774x887 sheets.  Label pills measured on the sheets.
COLOR_LAYOUT = Layout(
    ref_width=1774, background="black",
    animations={
        "idle":        ((55, 200),  (0, 600),     4),
        "sit":         ((55, 200),  (600, 1100),  3),
        "look_around": ((55, 200),  (1100, 1774), 4),
        "walk":        ((240, 350), (0, 850),     6),
        "run":         ((240, 350), (850, 1774),  6),
        "sleep":       ((395, 510), (0, 700),     4),
        "wake":        ((360, 510), (700, 1440),  4),
        "jump":        ((530, 680), (0, 700),     4),
        "play":        ((560, 680), (700, 1440),  4),
        "follow":      ((725, 887), (0, 500),     4),
        "carry":       ((715, 887), (500, 900),   2),
        "happy":       ((725, 887), (900, 1440),  4),
    },
    min_cat_area=2600, min_cat_height=55,
    labels=[(8, 56, 29, 404), (8, 56, 616, 855), (8, 56, 1120, 1476),
            (198, 246, 29, 295), (198, 246, 880, 1136),
            (358, 407, 29, 311), (358, 407, 722, 1134),
            (512, 561, 29, 301), (512, 561, 706, 965),
            (676, 727, 29, 493), (676, 727, 531, 893), (676, 727, 908, 1259)],
    blank=[(505, 860, 1440, 1774)],        # "Extra (optional)" panel
    erase=[(733, 758, 428, 446),           # small star touching the ear, follow frame 4
           (398, 424, 588, 610)],          # smallest "z" touching sleep frame 4
    erase_pink=[(724, 766, 1138, 1185)],   # heart touching the head, happy frame 2
)

# The tuxedo's black tail has the same colour as its sheet's background.
TUXEDO_LAYOUT = replace(COLOR_LAYOUT, solid=[(143, 183, 672, 712), (143, 183, 1136, 1174),
                                             (143, 183, 1410, 1446), (800, 862, 905, 965)])
# "follow" cats that touch are cut along their outlines instead of straight through.
SIAMESE_LAYOUT = replace(COLOR_LAYOUT, erase=COLOR_LAYOUT.erase + [(730, 860, 145, 147)])
FLUFFY_LAYOUT = replace(COLOR_LAYOUT, erase=COLOR_LAYOUT.erase + [
    (730, 860, 147, 148), (730, 793, 255, 256), (792, 793, 251, 256), (792, 860, 251, 252)])

# id, display name, sheet, layout
SKINS = [
    ("tabby",   "Grey Tabby",   "cat_sprite_sheet.png", TABBY_LAYOUT),
    ("orange",  "Orange Tabby", "sheets/orange.png",    COLOR_LAYOUT),
    ("tuxedo",  "Tuxedo",       "sheets/tuxedo.png",    TUXEDO_LAYOUT),
    ("siamese", "Siamese",      "sheets/siamese.png",   SIAMESE_LAYOUT),
    ("fluffy",  "Fluffy Grey",  "sheets/fluffy.png",    FLUFFY_LAYOUT),
]

# The smallest "z" lies on the back of these cats, and some of it is left after erasing.  The outline
# is drawn again from (x0, y0) to (x1, y1), and the fur below it is taken from row ``fur``.
HEAL = {
    ("orange", "sleep_3"): (104, 73, 120, 80, 83),
    ("fluffy", "sleep_3"): (114, 65, 132, 70, 73),
}

# Props come from the tabby sheet's Extra panel (y0, y1, x0, x1).
EXTRAS = {
    "emote_alert":    (472, 557, 1240, 1320),
    "emote_question": (472, 557, 1320, 1398),
    "emote_angry":    (472, 557, 1398, 1478),
    "emote_meow":     (562, 628, 1240, 1320),
    "emote_sweat":    (562, 628, 1320, 1398),
    "emote_sparkle":  (556, 628, 1398, 1478),
    "food_bowl":      (652, 706, 1240, 1312),
    "fish":           (652, 706, 1312, 1382),
    "heart":          (652, 706, 1382, 1434),
    "sparkle":        (652, 706, 1434, 1478),
}


# ----------------------------------------------------------------- background
def _border_connected(mask: np.ndarray) -> np.ndarray:
    labels, _ = ndimage.label(mask, structure=EIGHT)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    return np.isin(labels, border[border != 0])


def matte_black(rgb: np.ndarray, solid: list[Box], threshold: int = 10, ramp: int = 30) -> np.ndarray:
    """RGBA from a sheet drawn on solid black.  Inside the ``solid`` boxes, black
    fur that the background leaked into is closed again."""
    mx = rgb.max(axis=2)
    background = _border_connected(mx <= threshold)
    for y0, y1, x0, x1 in solid:
        fur = ~background[y0:y1, x0:x1]
        background[y0:y1, x0:x1] &= ~ndimage.binary_closing(fur, structure=EIGHT, iterations=6)
    alpha = np.where(background, 0.0, 1.0)
    near_bg = ndimage.binary_dilation(background, structure=EIGHT, iterations=2) & ~background
    alpha[near_bg] = np.clip((mx[near_bg] - threshold) / ramp, 0.0, 1.0)
    rgba = np.zeros(rgb.shape[:2] + (4,), dtype=np.float64)
    safe = np.maximum(alpha, 1e-3)[..., None]
    rgba[..., :3] = np.clip(rgb / safe, 0, 255)          # un-premultiply the edge
    rgba[..., 3] = alpha * 255
    rgba[alpha == 0] = 0
    return rgba.round().astype(np.uint8)


def remove_white_background(rgba: np.ndarray) -> np.ndarray:
    """Near-white pixels connected to the border -> transparent (if opaque)."""
    if (rgba[..., 3] < 250).mean() > 0.2:
        return rgba
    rgb = rgba[..., :3].astype(int)
    whiteish = (rgb.min(axis=2) >= 228) & (rgb.max(axis=2) - rgb.min(axis=2) <= 18)
    out = rgba.copy()
    out[_border_connected(whiteish)] = 0
    print("  removed an opaque white background")
    return out


def blank_labels(rgb: np.ndarray, layout: Layout) -> None:
    """Paint label pills, their purple glow and blank areas black (in place)."""
    for y0, y1, x0, x1 in layout.labels:
        # Ear tips start right under the pill, so its last rows lose only the border.
        rgb[max(0, y0 - 3):y1 - 4, max(0, x0 - 3):x1 + 3] = 0
        rim = rgb[y1 - 4:y1 + 3, max(0, x0 - 3):x1 + 3].astype(int)
        rim[(rim[..., 2] > rim[..., 0] + 3) & (rim[..., 2] > rim[..., 1] + 3)] = 0
        # what is left of the pill's border is a long flat line; an ear tip never is
        rim[ndimage.binary_opening(rim.max(axis=2) > 6, structure=np.ones((1, 18)))] = 0
        rgb[y1 - 4:y1 + 3, max(0, x0 - 3):x1 + 3] = rim
        glow = rgb[y1 + 3:y1 + 18, x0:x1].astype(int)       # dark purple tab under the pill
        r, g, b = glow[..., 0], glow[..., 1], glow[..., 2]
        purple = (glow.max(axis=2) < 90) & (b >= r - 4) & (b > g + 5)
        glow[purple] = 0
        rgb[y1 + 3:y1 + 18, x0:x1] = glow
    for y0, y1, x0, x1 in layout.blank:
        rgb[y0:y1, x0:x1] = 0


def load_sheet(path: Path, layout: Layout) -> tuple[np.ndarray, Layout]:
    img = Image.open(path).convert("RGBA")
    layout = layout.scaled(img.width / layout.ref_width)
    if layout.background == "black":
        rgb = np.asarray(img.convert("RGB")).copy()
        blank_labels(rgb, layout)
        for y0, y1, x0, x1 in layout.erase:
            rgb[y0:y1, x0:x1] = 0
        for y0, y1, x0, x1 in layout.erase_pink:
            box = rgb[y0:y1, x0:x1].astype(int)
            r, g, b = box[..., 0], box[..., 1], box[..., 2]
            heart = (r > g + 40) & (b > g + 20)                        # pink fill
            heart |= (box.max(axis=2) < 130) & (r > g + 10) & (b > g + 3)  # dark-pink outline
            heart = ndimage.binary_dilation(heart, structure=EIGHT) & (box.max(axis=2) < 130) | heart
            box[heart] = 0
            rgb[y0:y1, x0:x1] = box
        return matte_black(rgb, layout.solid), layout
    rgba = remove_white_background(np.asarray(img).copy())
    for y0, y1, x0, x1 in layout.erase:
        rgba[y0:y1, x0:x1] = 0
    return rgba, layout


# --------------------------------------------------------------- segmentation
def is_red(rgb: np.ndarray) -> np.ndarray:
    return (rgb[..., 0] > 150) & (rgb[..., 1] < 100) & (rgb[..., 2] < 110)


def frame_pixels(rgba: np.ndarray, labels: np.ndarray, keep: list[int]) -> np.ndarray:
    """RGBA image containing only the chosen shapes plus a 1 px soft edge."""
    sel = np.isin(labels, keep)
    edge = ndimage.binary_dilation(sel, structure=EIGHT, iterations=1)
    other_solid = (labels != 0) & ~sel
    mask = (sel | edge) & ~other_solid
    out = rgba.copy()
    out[..., 3] = np.where(mask, rgba[..., 3], 0)
    out[out[..., 3] < 8] = 0
    return out


def bbox(mask: np.ndarray) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(mask)
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1


def extract_cats(rgba: np.ndarray, layout: Layout) -> dict[str, list[dict]]:
    solid = rgba[..., 3] >= SOLID_ALPHA
    labels, _ = ndimage.label(solid, structure=EIGHT)
    red = is_red(rgba[..., :3])
    anims = {n: v for n, v in layout.animations.items()
             if not (n == "carry" and layout.carry_box)}
    groups: dict[str, list[dict]] = {name: [] for name in anims}
    yarn = []
    (py0, py1), (px0, px1), _n = layout.animations["play"]
    for idx, sl in enumerate(ndimage.find_objects(labels), start=1):
        if sl is None:
            continue
        comp = labels[sl] == idx
        area = int(comp.sum())
        h = sl[0].stop - sl[0].start
        cy, cx = (sl[0].start + sl[0].stop) / 2, (sl[1].start + sl[1].stop) / 2
        if (py0 <= cy < py1 and px0 <= cx < px1 and 150 < area < layout.min_cat_area
                and red[sl][comp].mean() > 0.5):
            yarn.append((idx, sl))
            continue
        if area < layout.min_cat_area or h < layout.min_cat_height:
            continue
        for name, ((y0, y1), (x0, x1), _c) in anims.items():
            if y0 <= cy < y1 and x0 <= cx < x1:
                groups[name].append({"labels": [idx], "x0": sl[1].start, "x1": sl[1].stop})
                break
    for idx, sl in yarn:  # ball of yarn belongs to the nearest play frame
        best = min(groups["play"], key=lambda f: abs(f["x1"] - sl[1].start))
        best["labels"].append(idx)

    result: dict[str, list[dict]] = {}
    for name, frames in groups.items():
        expected = anims[name][2]
        _split_touching(labels, frames, expected, name)
        if len(frames) != expected:
            raise SystemExit(f"  {name}: found {len(frames)} frames, expected {expected}")
        frames.sort(key=lambda f: f["x0"])
        result[name] = [{"img": frame_pixels(rgba, labels, f["labels"]), "body": f["labels"][0],
                         "labels": labels} for f in frames]

    if layout.carry_box:
        y0, y1, x0, x1 = layout.carry_box
        sub = np.zeros_like(rgba)
        sub[y0:y1, x0:x1] = rgba[y0:y1, x0:x1]
        sub_labels, _ = ndimage.label(sub[..., 3] >= SOLID_ALPHA, structure=EIGHT)
        big = sorted((sl[1].start, idx) for idx, sl in enumerate(ndimage.find_objects(sub_labels), 1)
                     if sl is not None and (sub_labels[sl] == idx).sum() >= layout.min_cat_area)
        expected = layout.animations["carry"][2]
        if len(big) != expected:
            raise SystemExit(f"  carry: found {len(big)} frames, expected {expected}")
        result["carry"] = [{"img": frame_pixels(sub, sub_labels, [idx]), "body": idx,
                            "labels": sub_labels} for _x, idx in big]
    return result


def _split_touching(labels: np.ndarray, frames: list[dict], expected: int, name: str) -> None:
    """Cats that touch on the sheet (e.g. a tail reaching the next cat) form one
    shape.  Split the widest shape at its narrowest columns until the frame
    count matches.  ``labels`` is updated in place."""
    while 0 < len(frames) < expected:
        widths = sorted(f["x1"] - f["x0"] for f in frames)
        typical = widths[len(widths) // 2] if len(frames) > 2 else widths[0]
        f = max(frames, key=lambda fr: fr["x1"] - fr["x0"])
        width = f["x1"] - f["x0"]
        parts = min(expected - len(frames) + 1, max(2, round(width / max(1, typical))))
        idx = f["labels"][0]
        ys, xs = np.nonzero(labels == idx)
        cols = np.bincount(xs - f["x0"], minlength=width)
        cuts, step = [], width / parts
        for j in range(1, parts):
            lo, hi = int(step * (j - 0.35)), int(step * (j + 0.35))
            cuts.append(lo + int(np.argmin(cols[lo:hi])))
        frames.remove(f)
        edges = [0] + cuts + [width]
        next_id = labels.max() + 1
        for j in range(parts):
            part = (xs - f["x0"] >= edges[j]) & (xs - f["x0"] < edges[j + 1])
            new_id = idx if j == 0 else next_id + j
            labels[ys[part], xs[part]] = new_id
            frames.append({"labels": [new_id], "x0": f["x0"] + edges[j], "x1": f["x0"] + edges[j + 1]})
        print(f"  {name}: split touching cats at x={[f['x0'] + c for c in cuts]}")


# ------------------------------------------------------------------ placement
def anchor_of(frame: dict, top_anchor: bool) -> tuple[float, int, int]:
    """(anchor x, top y, bottom y) in sheet coordinates."""
    img = frame["img"]
    y0, y1, _x0, _x1 = bbox(img[..., 3] > 0)
    body = (frame["labels"] == frame["body"]) & ~is_red(img[..., :3])
    ys, xs = np.nonzero(body)
    if top_anchor:  # carried: anchor on the grabbing hand at the top
        return float(xs[ys < ys.min() + 14].mean()), y0, y1
    return float(xs.mean()), y0, y1


def build_canvas(cats: dict[str, list[dict]]) -> tuple[int, int, dict]:
    placements: dict[str, list[tuple]] = {}
    half_w, height = 0.0, 0
    for name, frames in cats.items():
        top = name == "carry"
        info = [anchor_of(f, top) for f in frames]
        ground = max(i[2] for i in info)
        ceiling = min(i[1] for i in info)
        placements[name] = []
        for f, (ax, fy0, fy1) in zip(frames, info):
            fx0, fx1 = bbox(f["img"][..., 3] > 0)[2:]
            half_w = max(half_w, ax - fx0, fx1 - ax)
            height = max(height, (fy1 - ceiling) if top else (ground - fy0))
            placements[name].append((ax, fy0, fy1, ground, ceiling))
    w = int(np.ceil(half_w)) * 2 + 2 * MARGIN
    h = int(height) + 2 * MARGIN
    return w + w % 2, h + h % 2, placements


# Cats are drawn at different sizes on their sheets.  The app shows every cat with
# its sitting height scaled to this many pixels (manifest "size").
SITTING_HEIGHT = 115


def heal(img: Image.Image, x0: int, y0: int, x1: int, y1: int, fur: int) -> None:
    """Continue the outline of the back across a gap (in place)."""
    px = img.load()
    edge = [px[x0 - 1, y0 + i] for i in range(4)]         # soft edge, dark line, dark line, fur
    for x in range(x0, x1):
        t = (x - x0 + 1) / (x1 - x0 + 1)
        top = y0 + round((y1 - y0) * t ** 1.4)            # a round back: flat first, then steeper
        for y in range(top):
            px[x, y] = (0, 0, 0, 0)
        for y in range(top, fur):
            px[x, y] = edge[y - top] if y - top < 3 else px[x, fur]


ORDER = ["idle", "sit", "look_around", "walk", "run", "sleep", "wake",
         "jump", "play", "follow", "happy", "carry"]


def save_frames(skin_dir: Path, cats, w, h, placements, source: str) -> dict:
    if skin_dir.exists():
        shutil.rmtree(skin_dir)
    skin_dir.mkdir(parents=True)
    manifest = {"source": source, "frame_size": [w, h], "ground_y": h - MARGIN,
                "faces": "right", "animations": {}}
    for name in ORDER:
        frames = cats[name]
        files = []
        for i, (f, (ax, fy0, fy1, ground, ceiling)) in enumerate(zip(frames, placements[name])):
            img = Image.fromarray(f["img"].astype(np.uint8), "RGBA")
            y0, y1, x0, x1 = bbox(f["img"][..., 3] > 0)
            canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            px = int(round(w / 2 - (ax - x0)))
            py = MARGIN + (fy0 - ceiling) if name == "carry" else (h - MARGIN) - (ground - fy0)
            canvas.paste(img.crop((x0, y0, x1, y1)), (px, py))
            fn = f"{name}_{i}.png"
            if (skin_dir.name, f"{name}_{i}") in HEAL:
                heal(canvas, *HEAL[skin_dir.name, f"{name}_{i}"])
            canvas.save(skin_dir / fn, optimize=True)
            files.append(fn)
        manifest["animations"][name] = {"frames": files,
                                        "anchor": "top" if name == "carry" else "bottom"}
    manifest["animations"]["carry"]["grab_point"] = [w // 2, MARGIN + 6]
    y0, y1, _x0, _x1 = bbox(cats["idle"][0]["img"][..., 3] >= SOLID_ALPHA)
    manifest["size"] = round(SITTING_HEIGHT / (y1 - y0), 3)
    (skin_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


# ---------------------------------------------------------------- props/icons
def save_extras(rgba: np.ndarray, k: float) -> None:
    prop_dir = OUT / "props"
    prop_dir.mkdir(parents=True, exist_ok=True)
    for name, box in EXTRAS.items():
        y0, y1, x0, x1 = (int(round(v * k)) for v in box)
        sub = np.zeros_like(rgba)
        sub[y0:y1, x0:x1] = rgba[y0:y1, x0:x1]
        labels, _ = ndimage.label(sub[..., 3] >= SOLID_ALPHA, structure=EIGHT)
        keep = [idx for idx, sl in enumerate(ndimage.find_objects(labels), 1)
                if sl is not None and sl[0].start > y0 and sl[0].stop < y1
                and sl[1].start > x0 and sl[1].stop < x1 and (labels[sl] == idx).sum() >= 10]
        img = frame_pixels(sub, labels, keep)
        by0, by1, bx0, bx1 = bbox(img[..., 3] > 0)
        Image.fromarray(img.astype(np.uint8), "RGBA").crop((bx0, by0, bx1, by1)).save(
            prop_dir / f"{name}.png", optimize=True)


def save_icons() -> None:
    """App/tray/exe icon from ``logo.png`` (the cat face), else the tabby idle frame."""
    icon_dir = OUT / "icons"
    icon_dir.mkdir(parents=True, exist_ok=True)
    logo = ROOT / "logo.png"
    if logo.exists():
        arr = remove_white_background(np.asarray(Image.open(logo).convert("RGBA")).copy())
        arr[arr[..., 3] < 8] = 0
        y0, y1, x0, x1 = bbox(arr[..., 3] >= 100)
        src = Image.fromarray(arr, "RGBA").crop((x0, y0, x1, y1))
    else:
        src = Image.open(OUT / "cats" / "tabby" / "idle_0.png")
        src = src.crop(src.getbbox())
    side = max(src.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.paste(src, ((side - src.width) // 2, (side - src.height) // 2))
    sq.resize((256, 256), Image.LANCZOS).save(icon_dir / "cat.png")
    sq.save(icon_dir / "cat.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                         (64, 64), (128, 128), (256, 256)])


def save_contact_sheet(skin_dir: Path, manifest: dict, out: Path) -> None:
    w, h = manifest["frame_size"]
    anims = manifest["animations"]
    cols = max(len(a["frames"]) for a in anims.values())
    sheet = Image.new("RGBA", (cols * (w + 6) + 6, len(anims) * (h + 6) + 6), (60, 180, 120, 255))
    for r, a in enumerate(anims.values()):
        for c, fn in enumerate(a["frames"]):
            bg = Image.new("RGBA", (w, h), (90, 200, 140, 255))
            bg.alpha_composite(Image.open(skin_dir / fn))
            sheet.paste(bg, (6 + c * (w + 6), 6 + r * (h + 6)))
    sheet.save(out)


def save_lineup(skins: list[dict]) -> None:
    """All cats side by side (docs/cats.png)."""
    ims = []
    for s in skins:
        im = Image.open(OUT / "cats" / s["id"] / "idle_0.png")
        ims.append(im.crop(im.getbbox()))
    hmax = max(i.height for i in ims)
    sheet = Image.new("RGBA", (sum(i.width for i in ims) + 40 * (len(ims) + 1), hmax + 40), (0, 0, 0, 0))
    x = 40
    for im in ims:
        sheet.alpha_composite(im, (x, 20 + hmax - im.height))
        x += im.width + 40
    sheet.save(ROOT / "docs" / "cats.png")


def main() -> int:
    (ROOT / "docs").mkdir(exist_ok=True)
    old = OUT / "sprites"            # layout before multiple cats
    if old.exists():
        shutil.rmtree(old)
    skins = []
    for skin_id, name, sheet_rel, layout in SKINS:
        sheet = ROOT / sheet_rel
        if not sheet.exists():
            print(f"skip {skin_id}: {sheet_rel} not found", file=sys.stderr)
            continue
        print(f"{skin_id}: {sheet_rel}")
        rgba, scaled = load_sheet(sheet, layout)
        cats = extract_cats(rgba, scaled)
        w, h, placements = build_canvas(cats)
        skin_dir = OUT / "cats" / skin_id
        manifest = save_frames(skin_dir, cats, w, h, placements, sheet_rel)
        save_contact_sheet(skin_dir, manifest, ROOT / "docs" / f"sprites_{skin_id}.png")
        if skin_id == "tabby":
            save_extras(rgba, scaled.ref_width / TABBY_LAYOUT.ref_width)
        total = sum(len(a["frames"]) for a in manifest["animations"].values())
        print(f"  {total} frames, canvas {w}x{h}")
        skins.append({"id": skin_id, "name": name})
    if not skins:
        print("No sprite sheets found", file=sys.stderr)
        return 1
    (OUT / "cats" / "skins.json").write_text(json.dumps(skins, indent=2), encoding="utf-8")
    save_icons()
    save_lineup(skins)
    print(f"Wrote {len(skins)} cats -> {OUT / 'cats'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
