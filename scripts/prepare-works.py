"""Run with Pillow after adding or replacing original artwork."""
from pathlib import Path
from PIL import Image, ImageOps

root = Path(__file__).resolve().parents[1] / "public" / "works"
for folder, size, quality in [("preview", 224, 68), ("thumb", 360, 82), ("display", 1440, 86)]:
    target = root / folder
    target.mkdir(exist_ok=True)
    for path in sorted(root.glob("X-*.*")):
        if path.suffix.lower() not in (".png", ".jpg", ".webp", ".jpeg"): continue
        # Optional print master outside public/ keeps the original download intact.
        master = root.parents[1] / "art" / "works" / (path.stem + ".png")
        with Image.open(master if master.is_file() else path) as original:
            image = ImageOps.exif_transpose(original)
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            q = 79 if folder == "display" and path.stem == "X-009" else quality
            image.save(target / (path.stem + ".webp"), quality=q, method=5,
                       icc_profile=original.info.get("icc_profile", b"") if folder != "preview" else b"")
