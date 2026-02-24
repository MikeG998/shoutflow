"""Generate ShoutFlow application icon (.ico) for PyInstaller builds.

Run this before building to create the .ico file:
    python build_icon.py
"""

from PIL import Image, ImageDraw


def create_icon(size: int = 256) -> Image.Image:
    """Create a ShoutFlow icon matching the tray icon style."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Green circle (brand color)
    rgb = (34, 197, 94)
    margin = int(size * 0.06)
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=(*rgb, 255),
    )

    # Microphone shape in center (scaled to icon size)
    cx, cy = size // 2, size // 2
    mic_w = size // 6
    mic_h = size // 4

    # Mic body
    draw.rectangle(
        [cx - mic_w, cy - mic_h, cx + mic_w, cy + mic_h // 2],
        fill=(255, 255, 255, 230),
    )

    # Mic cup (arc below body)
    arc_pad = int(size * 0.05)
    draw.arc(
        [cx - mic_w - arc_pad, cy - 2, cx + mic_w + arc_pad, cy + mic_h],
        0, 180,
        fill=(255, 255, 255, 230),
        width=max(2, size // 32),
    )

    # Mic stand (vertical line below cup)
    stand_top = cy + mic_h - int(size * 0.02)
    stand_bottom = stand_top + int(size * 0.08)
    stand_w = max(2, size // 32)
    draw.rectangle(
        [cx - stand_w // 2, stand_top, cx + stand_w // 2, stand_bottom],
        fill=(255, 255, 255, 230),
    )

    return img


def main():
    # Generate icon at multiple sizes for best Windows appearance
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [create_icon(s) for s in sizes]

    # Save as .ico with all sizes embedded
    images[0].save(
        "shoutflow.ico",
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=images[1:],
    )
    print(f"Created shoutflow.ico with sizes: {sizes}")


if __name__ == "__main__":
    main()
