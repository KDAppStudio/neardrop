"""
NearDrop — Play Store Asset Generator
Generates:
  store-icon.png      512 x 512   (Play Store app icon)
  feature-graphic.png 1024 x 500  (Play Store banner)

Run from the docs/ folder:
  pip install Pillow
  python create_store_assets.py
"""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path


OUT = Path(__file__).parent

# ── colour palette ─────────────────────────────────────────────────────────────
BG_DARK   = (17,  24,  39)   # #111827
BG_CARD   = (31,  41,  55)   # #1F2937
BLUE      = (37,  99, 235)   # #2563EB
GREEN     = (22, 163,  74)   # #16A34A
WHITE     = (255, 255, 255)
WHITE70   = (255, 255, 255, 179)
GREY      = (156, 163, 175)  # #9CA3AF


# ── helpers ────────────────────────────────────────────────────────────────────
def rounded_rect(draw: ImageDraw.Draw, xy, radius, fill):
    x0, y0, x1, y1 = xy
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill)


def wifi_arcs(draw: ImageDraw.Draw, cx, cy, color, sizes, lw):
    """Draw concentric WiFi arcs centred on (cx, cy)."""
    for r in sizes:
        draw.arc([cx - r, cy - r, cx + r, cy + r],
                 start=210, end=330, fill=color, width=lw)


def dot(draw: ImageDraw.Draw, cx, cy, r, color):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)


def try_font(size):
    """Return a font — falls back to default if no system font found."""
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def try_font_bold(size):
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


# ── Store Icon — 512 × 512 ─────────────────────────────────────────────────────
def make_store_icon():
    SIZE = 512
    img  = Image.new("RGB", (SIZE, SIZE), BG_DARK)
    d    = ImageDraw.Draw(img)

    # Background circle
    pad = 24
    d.ellipse([pad, pad, SIZE - pad, SIZE - pad], fill=BLUE)

    # WiFi arcs
    cx, cy = SIZE // 2, int(SIZE * 0.58)
    lw = max(4, SIZE // 28)
    wifi_arcs(d, cx, cy, WHITE, [SIZE * 0.16, SIZE * 0.26, SIZE * 0.36], lw)

    # Centre dot
    dot(d, cx, cy + int(SIZE * 0.08), max(3, SIZE // 32), WHITE)

    img.save(OUT / "store-icon.png")
    print(f"  store-icon.png      {SIZE}×{SIZE}  saved")


# ── Feature Graphic — 1024 × 500 ──────────────────────────────────────────────
def make_feature_graphic():
    W, H = 1024, 500
    img  = Image.new("RGB", (W, H), BG_DARK)
    d    = ImageDraw.Draw(img)

    # ── subtle gradient feel via rectangles ──
    for i in range(H):
        alpha = 1 - i / H
        r = int(BG_DARK[0] + (BG_CARD[0] - BG_DARK[0]) * alpha * 0.4)
        g = int(BG_DARK[1] + (BG_CARD[1] - BG_DARK[1]) * alpha * 0.4)
        b = int(BG_DARK[2] + (BG_CARD[2] - BG_DARK[2]) * alpha * 0.4)
        d.line([(0, i), (W, i)], fill=(r, g, b))

    # ── left: icon circle ──
    cx, cy = 190, H // 2
    r_outer = 140
    d.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], fill=BLUE)

    lw = 9
    wifi_arcs(d, cx, cy + 18, WHITE, [50, 82, 114], lw)
    dot(d, cx, cy + 18 + 28, 10, WHITE)

    # ── right: text ──
    tx = 380

    # App name
    f_big  = try_font_bold(80)
    f_med  = try_font(32)
    f_sml  = try_font(26)

    d.text((tx, H // 2 - 80), "NearDrop", font=f_big, fill=WHITE)

    # Tagline
    d.text((tx + 4, H // 2 + 18), "WiFi File Transfer", font=f_med, fill=GREY)

    # Three feature bullets
    bullets = ["No cables", "No cloud", "No limits"]
    bx = tx + 4
    by = H // 2 + 74
    for bullet in bullets:
        # green dot
        dot(d, bx, by + 13, 6, GREEN)
        d.text((bx + 18, by), bullet, font=f_sml, fill=WHITE70)
        bx += d.textlength(bullet, font=f_sml) + 44

    img.save(OUT / "feature-graphic.png")
    print(f"  feature-graphic.png {W}×{H}  saved")


# ── entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print()
    print("Generating Play Store assets...")
    make_store_icon()
    make_feature_graphic()
    print()
    print("Done! Files are in the docs/ folder.")
    print()
