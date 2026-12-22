"""Loads the processed sprite frames and props and caches scaled copies."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QBitmap, QImage, QPixmap, QRegion

from .animation import SPECS

log = logging.getLogger(__name__)

PROPS = ("food_bowl", "fish", "heart", "sparkle", "emote_alert", "emote_question",
         "emote_angry", "emote_meow", "emote_sweat", "emote_sparkle")


class AssetError(RuntimeError):
    """Raised when sprite assets are missing or inconsistent."""


class SpriteLibrary:
    def __init__(self, assets_dir: Path, skin: str = "tabby") -> None:
        self.assets_dir = assets_dir
        self.skin = skin
        self.cat_dir = assets_dir / "cats" / skin
        manifest_path = self.cat_dir / "manifest.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AssetError(f"Cannot read sprite manifest {manifest_path}: {exc}") from exc

        # The sheets draw cats at different sizes; "size" evens them out.  The public
        # measurements below are in that common size, at scale 1.
        self.size = float(manifest.get("size", 1.0))
        pixel_w, pixel_h = manifest["frame_size"]
        self.frame_w, self.frame_h = pixel_w * self.size, pixel_h * self.size
        self.ground_y = manifest["ground_y"] * self.size
        grab = manifest["animations"]["carry"].get("grab_point", (pixel_w // 2, 10))
        self.grab_point = tuple(v * self.size for v in grab)
        self._heights: dict[tuple[str, int], float] = {}
        self._frames: dict[str, list[QImage]] = {}
        for name, info in manifest["animations"].items():
            images = []
            for fn in info["frames"]:
                img = QImage(str(self.cat_dir / fn))
                if img.isNull():
                    raise AssetError(f"Missing or unreadable sprite frame: {fn}")
                if (img.width(), img.height()) != (pixel_w, pixel_h):
                    raise AssetError(f"Frame {fn} is {img.width()}x{img.height()}, "
                                     f"expected {pixel_w}x{pixel_h}")
                images.append(img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied))
            self._frames[name] = images

        for spec_name, spec in SPECS.items():
            frames = self._frames.get(spec.sheet)
            if frames is None or max(spec.frames) >= len(frames):
                raise AssetError(f"Animation '{spec_name}' needs frames that are not in the manifest")
        if len(self._frames.get("jump", [])) < 4:
            raise AssetError("The 'jump' animation needs 4 frames")

        self._props: dict[str, QImage] = {}
        for name in PROPS:
            img = QImage(str(assets_dir / "props" / f"{name}.png"))
            if img.isNull():
                log.warning("Prop image missing: %s", name)
                continue
            self._props[name] = img
        self._cache: dict[tuple, QPixmap] = {}
        log.info("Loaded cat '%s': %d animations (%d frames, %dx%d) and %d props",
                 skin, len(self._frames), sum(map(len, self._frames.values())),
                 pixel_w, pixel_h, len(self._props))

    @staticmethod
    def _scaled(img: QImage, factor: float, dpr: float) -> QPixmap:
        device = factor * dpr
        w = max(1, round(img.width() * device))
        h = max(1, round(img.height() * device))
        if abs(device - 1.0) < 1e-6:
            pix = QPixmap.fromImage(img)
        else:
            # Whole-number factors keep crisp pixels; others need smoothing.
            mode = (Qt.TransformationMode.FastTransformation if abs(device - round(device)) < 1e-6
                    else Qt.TransformationMode.SmoothTransformation)
            pix = QPixmap.fromImage(img.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, mode))
        pix.setDevicePixelRatio(dpr)
        return pix

    def frame(self, sheet: str, index: int, scale: float, dpr: float) -> QPixmap:
        key = ("f", sheet, index, scale, dpr)
        pix = self._cache.get(key)
        if pix is None:
            pix = self._scaled(self._frames[sheet][index], scale * self.size, dpr)
            self._cache[key] = pix
        return pix

    def height(self, sheet: str, index: int) -> float:
        """How tall the cat is in this frame, from its feet (at scale 1)."""
        key = (sheet, index)
        if key not in self._heights:
            mask = QBitmap.fromImage(self._frames[sheet][index].createAlphaMask())
            top = QRegion(mask).boundingRect().top()
            self._heights[key] = self.ground_y - top * self.size
        return self._heights[key]

    def prop(self, name: str, scale: float, dpr: float) -> QPixmap | None:
        img = self._props.get(name)
        if img is None:
            return None
        key = ("p", name, scale, dpr)
        pix = self._cache.get(key)
        if pix is None:
            pix = self._scaled(img, scale, dpr)
            self._cache[key] = pix
        return pix

    def clear_cache(self) -> None:
        self._cache.clear()

    def icon_path(self) -> Path:
        return self.assets_dir / "icons" / "cat.png"
