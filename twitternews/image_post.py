"""
Square (1080x1080) text-only images for the daily post. There are 14 layouts that share the
brand palette, logo and fonts; each post picks one at random.
No article photos are used, to avoid copyright issues.
"""
import os
import random
from typing import Callable, List, Optional

from PIL import Image, ImageDraw, ImageFont

ASSETS = os.path.join(os.path.dirname(__file__), "..", "InstagramNews")
FONT_BOLD = os.path.join(ASSETS, "Fonts", "Roboto-Bold.ttf")
FONT_REG = os.path.join(ASSETS, "Fonts", "Roboto-Regular.ttf")
LOGO_ON_LIGHT = os.path.join(ASSETS, "Backgrounds", "LogoOnLight.png")
LOGO_ON_DARK = os.path.join(ASSETS, "Backgrounds", "LogoOnDark.png")
LOGO_GREYS_ON_LIGHT = os.path.join(ASSETS, "Backgrounds", "LogoGreysOnLight.png")
LOGO_GREYS_ON_DARK = os.path.join(ASSETS, "Backgrounds", "LogoGreysOnDark.png")

SIZE = 1080
MARGIN = 80
# Brand manual: the brand blue (azul-aldea), lighter tints of it, ink, light grey and white.
# Cyan and navy stay in the logo only.
BLUE = (11, 65, 220, 255)        # azul-aldea #0B41DC
BLUE_MID = (52, 97, 226, 255)    # the brand blue at 83% #3461E2
BLUE_LIGHT = (133, 160, 238, 255)  # the brand blue at 50% #85A0EE: accents on dark backgrounds
DARK = (17, 24, 39, 255)         # tinta #111827
BLACK = (0, 0, 0, 255)
GREY = (102, 99, 92, 255)        # gris-marca #66635C
OFF_WHITE = (243, 244, 246, 255)   # fondo #F3F4F6
WHITE = (255, 255, 255, 255)

KICKER = "MERCADO INMOBILIARIO"
HANDLE = "@AldeaAI"

_BOLD_CACHE = {}


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _BOLD_CACHE:
        _BOLD_CACHE[key] = ImageFont.truetype(path, size)
    return _BOLD_CACHE[key]


def _logo(size: int, on_dark: bool = False, greys: bool = False) -> Image.Image:
    """The Aldea logo with a transparent background, centered in a `size` square.
    Colour or greys, in the version for light or dark backgrounds (manual de marca)."""
    path = {(False, False): LOGO_ON_LIGHT, (True, False): LOGO_ON_DARK,
            (False, True): LOGO_GREYS_ON_LIGHT, (True, True): LOGO_GREYS_ON_DARK}[(on_dark, greys)]
    logo = Image.open(path).convert("RGBA")
    scale = size / max(logo.size)
    logo = logo.resize((round(logo.width * scale), round(logo.height * scale)), Image.LANCZOS)
    tile = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    tile.alpha_composite(logo, ((size - logo.width) // 2, (size - logo.height) // 2))
    return tile


def _gradient(c1, c2) -> Image.Image:
    """Diagonal gradient from c1 (top-left) to c2 (bottom-right)."""
    layer = Image.new("RGBA", (SIZE, SIZE))
    draw = ImageDraw.Draw(layer)
    for i in range(2 * SIZE):
        t = min(1.0, i / (2 * SIZE))
        color = tuple(int(c1[k] * (1 - t) + c2[k] * t) for k in range(3)) + (255,)
        draw.line([(i, 0), (0, i)], fill=color, width=2)
    return layer


def _wrap(text: str, font, width: int) -> List[str]:
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if probe.textbbox((0, 0), trial, font=font)[2] <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _headline(canvas, text: str, x: int, y: int, width: int, bottom: int, color,
              align: str = "left", sizes=range(66, 41, -2)) -> None:
    """Draw the headline at the largest size that fits the width and the space down to `bottom`."""
    draw = ImageDraw.Draw(canvas)
    for size in sizes:
        font = _font(FONT_BOLD, size)
        step = int(size * 1.27)
        lines = _wrap(text, font, width)
        if y + len(lines) * step <= bottom:
            break
    else:
        # Nothing fits: keep the lines that fit and end with an ellipsis
        max_lines = max(1, (bottom - y) // step)
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" ,.;:") + "…"
        print(f"[image_post] headline too long, truncated to {max_lines} lines")
    for line in lines:
        w = draw.textbbox((0, 0), line, font=font)[2]
        xx = _align_x(align, x, width, w)
        draw.text((xx, y), line, font=font, fill=color)
        y += step


def _align_x(align: str, x: int, width: int, w: int) -> int:
    if align == "center":
        return x + (width - w) // 2
    return x


def _kicker(canvas, x: int, y: int, color, align: str = "left", width: int = 0) -> None:
    draw = ImageDraw.Draw(canvas)
    font = _font(FONT_BOLD, 34)
    w = draw.textbbox((0, 0), KICKER, font=font)[2]
    draw.text((_align_x(align, x, width, w), y), KICKER, font=font, fill=color)


def _pill(canvas, x: int, y: int, bg, fg, align: str = "left", width: int = 0) -> None:
    draw = ImageDraw.Draw(canvas)
    font = _font(FONT_REG, 34)
    b = draw.textbbox((0, 0), HANDLE, font=font)
    px, py = 28, 14
    w, h = b[2] - b[0] + 2 * px, b[3] - b[1] + 2 * py
    xx = _align_x(align, x, width, w)
    draw.rounded_rectangle([(xx, y), (xx + w, y + h)], radius=h // 2, fill=bg)
    draw.text((xx + px, y + py - b[1]), HANDLE, font=font, fill=fg)


def _new(bg) -> Image.Image:
    return Image.new("RGBA", (SIZE, SIZE), bg)


# Each layout takes the headline text and returns the finished canvas.
# Coordinates are in pixels on the 1080x1080 square.

def _layout_1(text):  # off-white, light-blue top-left and blue bottom-right triangles
    c = _new(OFF_WHITE); d = ImageDraw.Draw(c)
    d.polygon([(0, 0), (300, 0), (0, 240)], fill=BLUE_LIGHT)
    d.polygon([(SIZE, SIZE), (SIZE, 800), (640, SIZE)], fill=BLUE)
    c.alpha_composite(_logo(170), (SIZE - 170 - MARGIN + 10, MARGIN - 10))
    _kicker(c, MARGIN, 400, BLUE)
    _headline(c, text, MARGIN, 460, SIZE - 2 * MARGIN - 120, 900, DARK)
    _pill(c, MARGIN, 960, BLUE, WHITE)
    return c


def _layout_2(text):  # off-white with a thin blue bar on top, logo left
    c = _new(OFF_WHITE)
    ImageDraw.Draw(c).rectangle([(0, 0), (SIZE, 16)], fill=BLUE)
    c.alpha_composite(_logo(150), (MARGIN, MARGIN + 20))
    _kicker(c, MARGIN, 420, BLUE)
    _headline(c, text, MARGIN, 480, SIZE - 2 * MARGIN, 900, DARK)
    _pill(c, MARGIN, 960, DARK, WHITE)
    return c


def _layout_3(text):  # dark, blue top-left corner, logo top-right
    c = _new(DARK)
    ImageDraw.Draw(c).polygon([(0, 0), (260, 0), (0, 200)], fill=BLUE)
    c.alpha_composite(_logo(170, on_dark=True), (SIZE - 170 - MARGIN + 10, MARGIN - 10))
    _kicker(c, MARGIN, 400, BLUE_LIGHT)
    _headline(c, text, MARGIN, 460, SIZE - 2 * MARGIN, 900, WHITE)
    _pill(c, MARGIN, 960, BLUE, WHITE)
    return c


def _layout_4(text):  # dark, blue bottom-right corner, logo bottom-left
    c = _new(DARK)
    ImageDraw.Draw(c).polygon([(SIZE, SIZE), (SIZE, 680), (680, SIZE)], fill=BLUE)
    c.alpha_composite(_logo(130, on_dark=True), (MARGIN, MARGIN))
    _kicker(c, MARGIN, 320, BLUE_LIGHT)
    _headline(c, text, MARGIN, 380, SIZE - 2 * MARGIN - 200, 900, WHITE)
    _pill(c, MARGIN, 960, WHITE, DARK)
    return c


def _layout_5(text):  # dark, blue band across the top third, logo centered in the band
    c = _new(DARK)
    ImageDraw.Draw(c).rectangle([(0, 0), (SIZE, 300)], fill=BLUE)
    c.alpha_composite(_logo(180, on_dark=True), ((SIZE - 180) // 2, 60))
    _kicker(c, MARGIN, 380, BLUE_LIGHT)
    _headline(c, text, MARGIN, 440, SIZE - 2 * MARGIN, 900, WHITE)
    _pill(c, MARGIN, 960, BLUE, WHITE)
    return c


def _layout_6(text):  # diagonal gradient within the brand blue, white text, logo top-right
    c = _gradient(BLUE_MID, BLUE)
    c.alpha_composite(_logo(150, on_dark=True), (SIZE - 150 - MARGIN + 10, MARGIN - 10))
    _kicker(c, MARGIN, 400, WHITE)
    _headline(c, text, MARGIN, 460, SIZE - 2 * MARGIN, 900, WHITE)
    _pill(c, MARGIN, 960, WHITE, BLUE)
    return c


def _layout_7(text):  # off-white, centered, logo centered at the top
    c = _new(OFF_WHITE)
    c.alpha_composite(_logo(190), ((SIZE - 190) // 2, 90))
    _kicker(c, MARGIN, 400, BLUE, "center", SIZE - 2 * MARGIN)
    _headline(c, text, MARGIN, 460, SIZE - 2 * MARGIN, 880, DARK, "center")
    _pill(c, 0, 960, BLUE, WHITE, "center", SIZE)
    return c


def _layout_8(text):  # off-white, blue vertical bar, text indented
    c = _new(OFF_WHITE)
    ImageDraw.Draw(c).rectangle([(MARGIN, 380), (MARGIN + 14, 880)], fill=BLUE)
    c.alpha_composite(_logo(140), (SIZE - 140 - MARGIN + 10, MARGIN - 10))
    _kicker(c, MARGIN + 50, 380, BLUE)
    _headline(c, text, MARGIN + 50, 440, SIZE - 2 * MARGIN - 120, 900, DARK)
    _pill(c, MARGIN + 50, 960, DARK, WHITE)
    return c


def _layout_9(text):  # dark, centered, logo centered at the top
    c = _new(DARK)
    c.alpha_composite(_logo(170, on_dark=True), ((SIZE - 170) // 2, 80))
    _kicker(c, MARGIN, 360, BLUE_LIGHT, "center", SIZE - 2 * MARGIN)
    _headline(c, text, MARGIN, 420, SIZE - 2 * MARGIN, 900, WHITE, "center")
    _pill(c, 0, 960, BLUE, WHITE, "center", SIZE)
    return c


def _layout_10(text):  # off-white with a blue block behind the headline
    c = _new(OFF_WHITE)
    ImageDraw.Draw(c).rectangle([(0, 430), (SIZE, 850)], fill=BLUE)
    c.alpha_composite(_logo(150), (MARGIN, MARGIN + 20))
    _kicker(c, MARGIN, 360, BLUE)
    _headline(c, text, MARGIN, 470, SIZE - 2 * MARGIN, 850, WHITE)
    _pill(c, MARGIN, 930, BLUE, WHITE)
    return c


def _layout_11(text):  # dark, blue diagonal line near the bottom
    c = _new(DARK)
    ImageDraw.Draw(c).polygon([(0, 900), (SIZE, 780), (SIZE, 820), (0, 920)], fill=BLUE)
    c.alpha_composite(_logo(150, on_dark=True), (SIZE - 150 - MARGIN + 10, MARGIN - 10))
    _kicker(c, MARGIN, 250, BLUE_LIGHT)
    _headline(c, text, MARGIN, 310, SIZE - 2 * MARGIN, 700, WHITE)
    _pill(c, MARGIN, 960, BLUE, WHITE)
    return c


def _layout_12(text):  # off-white top with the logo, blue bottom with the headline
    c = _new(OFF_WHITE)
    ImageDraw.Draw(c).rectangle([(0, 400), (SIZE, SIZE)], fill=BLUE)
    c.alpha_composite(_logo(190), ((SIZE - 190) // 2, 60))
    _kicker(c, MARGIN, 300, BLUE, "center", SIZE - 2 * MARGIN)
    _headline(c, text, MARGIN, 450, SIZE - 2 * MARGIN, 950, WHITE, "center")
    _pill(c, 0, 970, WHITE, BLUE, "center", SIZE)
    return c


def _layout_13(text):  # white, black and grey only: the greys logo on white
    c = _new(WHITE)
    ImageDraw.Draw(c).rectangle([(0, 0), (SIZE, 16)], fill=BLACK)
    c.alpha_composite(_logo(170, greys=True), (MARGIN, MARGIN + 10))
    _kicker(c, MARGIN, 400, GREY)
    _headline(c, text, MARGIN, 460, SIZE - 2 * MARGIN, 900, BLACK)
    _pill(c, MARGIN, 960, BLACK, WHITE)
    return c


def _layout_14(text):  # black, white and grey only: the greys logo on black, centered
    c = _new(BLACK)
    c.alpha_composite(_logo(180, on_dark=True, greys=True), ((SIZE - 180) // 2, 80))
    _kicker(c, MARGIN, 380, (204, 204, 204, 255), "center", SIZE - 2 * MARGIN)
    _headline(c, text, MARGIN, 440, SIZE - 2 * MARGIN, 900, WHITE, "center")
    _pill(c, 0, 960, WHITE, BLACK, "center", SIZE)
    return c


LAYOUTS: List[Callable[[str], Image.Image]] = [
    _layout_1, _layout_2, _layout_3, _layout_4, _layout_5, _layout_6,
    _layout_7, _layout_8, _layout_9, _layout_10, _layout_11, _layout_12,
    _layout_13, _layout_14,
]


def layout_index() -> int:
    """Pick a layout at random for this post."""
    return random.randrange(len(LAYOUTS))


def build_post_image(text: str, out_path: str, layout: Optional[int] = None) -> str:
    """Render the post image to `out_path` (a .jpg path is saved as JPEG) and return that path."""
    index = layout_index() if layout is None else layout
    print(f"[image_post] layout {index + 1} of {len(LAYOUTS)}")
    canvas = LAYOUTS[index](text)
    canvas.convert("RGB").save(out_path, quality=95)
    return out_path
