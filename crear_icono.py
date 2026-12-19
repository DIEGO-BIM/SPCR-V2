"""Icono: rayo sobre edificio navy."""

from __future__ import annotations

from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

OUT = Path(__file__).resolve().parent / "icono.ico"
NAVY = (15, 42, 68, 255)
NAVY2 = (22, 58, 88, 255)
COPPER = (196, 132, 58, 255)
LT = (224, 164, 92, 255)
SKY = (126, 176, 212, 255)


def render(size: int):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = max(1, size // 32)
    rad = max(2, size // 6)
    d.rounded_rectangle([m, m, size - m - 1, size - m - 1], radius=rad, fill=NAVY)
    inner = m + max(1, size // 18)
    d.rounded_rectangle([inner, inner, size - inner - 1, size - inner - 1], radius=max(2, rad - 2), fill=NAVY2)
    # edificio
    bx0, by0 = size * 0.22, size * 0.48
    bx1, by1 = size * 0.78, size * 0.82
    d.rectangle([bx0, by0, bx1, by1], fill=(30, 58, 79, 255), outline=SKY)
    lw = max(1, size // 28)
    for i in range(3):
        x = bx0 + (i + 1) * (bx1 - bx0) / 4
        d.line([(x, by0 + 2), (x, by1 - 2)], fill=SKY, width=lw)
    # rayo
    cx = size * 0.52
    pts = [
        (cx - size * 0.06, size * 0.18),
        (cx + size * 0.08, size * 0.18),
        (cx + size * 0.00, size * 0.38),
        (cx + size * 0.10, size * 0.38),
        (cx - size * 0.12, size * 0.68),
        (cx - size * 0.02, size * 0.44),
        (cx - size * 0.12, size * 0.44),
    ]
    d.polygon(pts, fill=LT, outline=COPPER)
    return img


def main():
    if Image is None:
        print("Pillow no está instalado; se omite el .ico")
        return
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [render(s) for s in sizes]
    images[-1].save(OUT, format="ICO", sizes=[(s, s) for s in sizes], append_images=images[:-1])
    images[-1].save(OUT.with_suffix(".png"))
    print("icono:", OUT)


if __name__ == "__main__":
    main()
