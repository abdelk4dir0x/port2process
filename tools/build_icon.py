"""Generate assets/app.ico from assets/logo.png (Windows window/taskbar icon)."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "assets" / "logo.png"
target = ROOT / "assets" / "app.ico"

image = Image.open(source).convert("RGBA")
# Trim transparent padding so the mark fills the icon.
bbox = image.getbbox()
if bbox:
    image = image.crop(bbox)
side = max(image.size)
canvas = Image.new("RGBA", (side, side), (255, 255, 255, 0))
canvas.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
canvas.save(target, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(target, target.stat().st_size)
