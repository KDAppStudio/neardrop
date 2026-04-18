"""
NearDrop — Icon Generator
Creates neardrop.ico using Pillow (no external assets needed).
Run once before building with PyInstaller.
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path


def draw_icon(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Background circle — deep blue
    padding = size * 0.04
    d.ellipse(
        [padding, padding, size - padding, size - padding],
        fill=(37, 99, 235, 255),
    )

    # WiFi arcs (3 arcs, centred in lower half)
    cx = size / 2
    cy = size * 0.58
    arc_color = (255, 255, 255, 230)
    line_w = max(2, int(size * 0.07))

    for i, radius in enumerate([size * 0.18, size * 0.30, size * 0.42]):
        x0 = cx - radius
        y0 = cy - radius
        x1 = cx + radius
        y1 = cy + radius
        d.arc([x0, y0, x1, y1], start=210, end=330, fill=arc_color, width=line_w)

    # Dot at the bottom centre of the arcs
    dot_r = max(2, int(size * 0.06))
    d.ellipse(
        [cx - dot_r, cy + size * 0.06 - dot_r,
         cx + dot_r, cy + size * 0.06 + dot_r],
        fill=(255, 255, 255, 255),
    )

    return img


def main():
    out = Path(__file__).parent / "neardrop.ico"

    sizes = [16, 32, 48, 64, 128, 256]
    frames = [draw_icon(s) for s in sizes]

    # Save as multi-size .ico
    frames[0].save(
        out,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=frames[1:],
    )
    print(f"Icon saved: {out}")


if __name__ == "__main__":
    main()
