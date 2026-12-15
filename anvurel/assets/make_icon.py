"""Draw the ANVUREL icon: a blue tile with a white waveform. Run from the anvurel folder to rebuild assets/anvurel.ico."""

from pathlib import Path

from PIL import Image, ImageDraw

BLUE, WHITE = (31, 95, 139, 255), (255, 255, 255, 255)
HEIGHTS = (0.28, 0.55, 0.82, 0.48, 0.66, 0.34, 0.18)


def tile(size=1024):
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=size * 0.22, fill=BLUE)
    bar, gap = size * 0.075, size * 0.045
    width = len(HEIGHTS) * bar + (len(HEIGHTS) - 1) * gap
    x = (size - width) / 2
    for h in HEIGHTS:
        half = size * h / 2
        draw.rounded_rectangle((x, size / 2 - half, x + bar, size / 2 + half), radius=bar / 2, fill=WHITE)
        x += bar + gap
    return image


if __name__ == '__main__':
    here = Path(__file__).resolve().parent
    big = tile()
    big.save(here / 'anvurel.ico', sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    big.resize((256, 256), Image.LANCZOS).save(here / 'anvurel.png')
