"""Run with Pillow after adding or replacing original artwork."""
from pathlib import Path
from PIL import Image, ImageOps

root = Path(__file__).resolve().parents[1] / "public" / "works"
for folder, size, quality in [("preview", 224, 68), ("thumb", 360, 82), ("display", 1440, 86)]:
    target = root / folder
    target.mkdir(exist_ok=True)
    for path in sorted(root.glob("X-*.*")):
        if path.suffix.lower() not in (".png", ".jpg", ".webp", ".jpeg"): continue
        with Image.open(path) as original:
            image = ImageOps.exif_transpose(original)
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            image.save(target / (path.stem + ".webp"), quality=quality, method=5,
                       icc_profile=original.info.get("icc_profile", b"") if folder != "preview" else b"")
