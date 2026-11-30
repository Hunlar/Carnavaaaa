"""Normalize bundled banner images to Telegram-safe JPEG files."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps


@lru_cache(maxsize=8)
def telegram_safe_banner(source_path: str) -> Path | None:
    source = Path(source_path)
    if not source.is_file():
        return None
    output = source.with_name(f"{source.stem}.telegram.jpg")
    try:
        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original)
            image.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
            if image.mode in ("RGBA", "LA"):
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, "white")
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")
            image.save(output, "JPEG", quality=85, optimize=True, progressive=False, subsampling=2)
        return output
    except Exception:
        return None
