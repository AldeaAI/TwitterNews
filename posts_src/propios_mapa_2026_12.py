"""
Price map carousel (Aldea AI asking prices): 26 December 2026. Run from the repo root:
    python -m posts_src.propios_mapa_2026_12

The squares are the website's price map (www.aldeaai.co/mapa-de-precios, read from its public API):
median asking price per m² in ~550 m cells over the last 12 months, cells with fewer than 5 listings
left out. The base map is the standard OpenStreetMap style, like the website (tiles cached in
~/.cache/aldea-osm-tiles, downloaded once); OpenStreetMap's licence requires the credit on the image.
Labels and the legend are placed where they cover no square; a label that does not fit near its
place is left out.
"""
import json
import math
import os
import time
import urllib.request

from PIL import Image, ImageDraw

from posts_src.common import SITE, write_post
from twitternews.image_post import FONT_BOLD, FONT_REG, _font, _logo, _wrap

W, H, M = 1080, 1350, 80
BLUE, INK, MUTED, GRID = "#0B41DC", "#111827", "#6B7280", "#E5E7EB"
RAMP = ["#D3DDF9", "#ACBEF3", "#85A0EE", "#5E82E8", "#3461E2", "#0B41DC"]  # same as the website
TILES = os.path.expanduser("~/.cache/aldea-osm-tiles")
UA = {"User-Agent": "aldea-map-render/1.0 (static images)"}
T, Z, SS = 256, 13, 2
BOT = H - 130


def gpx(lat, lon):
    n = 2 ** Z * T
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def tile(tx, ty):
    path = os.path.join(TILES, f"{Z}_{tx}_{ty}.png")
    if not os.path.exists(path):
        os.makedirs(TILES, exist_ok=True)
        req = urllib.request.Request(f"https://tile.openstreetmap.org/{Z}/{tx}/{ty}.png", headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as f:
            f.write(r.read())
        time.sleep(0.3)
    return Image.open(path).convert("RGB")


def price_map(region, group):
    req = urllib.request.Request(f"{SITE}/api/avaluo/mapa?region={region}&group={group}", headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def map_slide(region, group, title, plural, lat0, lat1, lon_c, labels):
    data = price_map(region, group)
    if data["since"] != "2025-12-01":
        raise SystemExit(f"map period changed ({data['since']}): update the subtitle")
    top = 120 + 64 * len(_wrap(title, _font(FONT_BOLD, 54), W - 2 * M)) + 60
    mw, mh = W, BOT - top
    _, ya = gpx(lat1, 0)
    _, yb = gpx(lat0, 0)
    scale = mh / (yb - ya)
    cx, _ = gpx(0, lon_c)
    x0, x1 = cx - mw / scale / 2, cx + mw / scale / 2

    def to_map(lat, lon, k=1):
        x, y = gpx(lat, lon)
        return (x - x0) * scale * k, (y - ya) * scale * k

    tx0, tx1, ty0, ty1 = int(x0 // T), int(x1 // T), int(ya // T), int(yb // T)
    mosaic = Image.new("RGB", ((tx1 - tx0 + 1) * T, (ty1 - ty0 + 1) * T))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            mosaic.paste(tile(tx, ty), ((tx - tx0) * T, (ty - ty0) * T))
    base = mosaic.crop((int(x0 - tx0 * T), int(ya - ty0 * T), int(x1 - tx0 * T), int(yb - ty0 * T)))
    base = base.resize((mw * SS, mh * SS), Image.LANCZOS)

    # squares as on the website: 75% opacity, thin white edge
    breaks, s = data["breaks"], data["cell_degrees"]
    colour = lambda v: RAMP[min(next((k for k, b in enumerate(breaks) if v < b), len(breaks)), len(RAMP) - 1)]
    over = Image.new("RGBA", base.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    taken = []
    for c in data["cells"]:
        a = to_map(c["lat"] + s / 2, c["lon"] - s / 2, SS)
        b = to_map(c["lat"] - s / 2, c["lon"] + s / 2, SS)
        hx = colour(c["median"]).lstrip("#")
        od.rectangle((a[0], a[1], b[0], b[1]), fill=tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4)) + (191,),
                     outline=(255, 255, 255, 255), width=SS)
        taken.append((a[0] / SS, a[1] / SS, b[0] / SS, b[1] / SS))
    base = Image.alpha_composite(base.convert("RGBA"), over).convert("RGB").resize((mw, mh), Image.LANCZOS)
    draw = ImageDraw.Draw(base)

    def free(r, pad=4):
        if r[0] < 10 or r[1] < 10 or r[2] > mw - 10 or r[3] > mh - 10:
            return False
        return not any(r[0] - pad < q[2] and q[0] < r[2] + pad and r[1] - pad < q[3] and q[1] < r[3] + pad for q in taken)

    # legend in the first free corner
    lw, lh = 320, 390
    for lx, ly in [(mw - lw - 24, 24), (24, 24), (mw - lw - 24, mh - lh - 24), (24, mh - lh - 24)]:
        if free((lx, ly, lx + lw, ly + lh)):
            break
    else:
        raise SystemExit(f"{region} {group}: no free corner for the legend")
    mm = lambda v: f"{v / 1e6:.1f}".replace(".", ",")
    rows = [f"Menos de {mm(breaks[0])}"] + [f"{mm(a)} a {mm(b)}" for a, b in zip(breaks, breaks[1:])] + [f"Más de {mm(breaks[-1])}"]
    draw.rounded_rectangle((lx, ly, lx + lw, ly + lh), radius=12, fill="#FFFFFF", outline=GRID, width=2)
    draw.text((lx + 24, ly + 20), "Millones de $ por m²", font=_font(FONT_BOLD, 26), fill=INK)
    for i, (text, c) in enumerate(zip(rows, RAMP)):
        y = ly + 70 + i * 48
        draw.rounded_rectangle((lx + 24, y, lx + 58, y + 34), radius=4, fill=c)
        draw.text((lx + 74, y + 2), text, font=_font(FONT_REG, 27), fill=INK)
    draw.text((lx + 24, ly + 70 + 6 * 48 + 4), "Sin color: pocos datos.", font=_font(FONT_REG, 22), fill=MUTED)
    taken.append((lx, ly, lx + lw, ly + lh))

    # labels: nearest free spot within ~130 px of the place, else left out
    font = _font(FONT_BOLD, 30)
    for name, (lat, lon) in labels.items():
        x, y = to_map(lat, lon)
        tw = draw.textlength(name, font=font)
        spot = None
        for rad in range(0, 130, 6):
            steps = max(1, rad // 4)
            for k in range(steps):
                px_, py_ = x + rad * math.cos(2 * math.pi * k / steps), y + rad * math.sin(2 * math.pi * k / steps)
                r = (px_ - tw / 2 - 10, py_ - 22, px_ + tw / 2 + 10, py_ + 22)
                if free(r):
                    spot = (px_, py_, r)
                    break
            if spot:
                break
        if not spot:
            print(f"  label left out: {name}")
            continue
        px_, py_, r = spot
        draw.rounded_rectangle(r, radius=6, fill="#FFFFFF")
        draw.text((px_ - tw / 2, py_ - 18), name, font=font, fill=INK)
        taken.append(r)

    img = Image.new("RGB", (W, H), "#FFFFFF")
    d = ImageDraw.Draw(img)
    d.text((M, 70), "PRECIO DE OFERTA · ALDEA AI", font=_font(FONT_BOLD, 28), fill=BLUE)
    y = 120
    for line in _wrap(title, _font(FONT_BOLD, 54), W - 2 * M):
        d.text((M, y), line, font=_font(FONT_BOLD, 54), fill=INK)
        y += 64
    used = "usadas" if group == "casa" else "usados"
    d.text((M, y + 8), f"Precio mediano por m², {plural} {used}, dic. 2025 a dic. 2026.", font=_font(FONT_REG, 26), fill=MUTED)
    img.paste(base, (0, top))
    d.text((M, H - 112), "Mapa: © colaboradores de OpenStreetMap", font=_font(FONT_REG, 20), fill=MUTED)
    d.text((M, H - 75), "AldeaAI.co", font=_font(FONT_BOLD, 30), fill=BLUE)
    logo = _logo(110)
    img.paste(logo, (W - M - 110 + 8, H - 115), logo)
    return img


def closing_slide():
    img = Image.new("RGB", (W, H), BLUE)
    d = ImageDraw.Draw(img)

    def para(text, y, size, bold=False, gap=1.25):
        f = _font(FONT_BOLD if bold else FONT_REG, size)
        for line in _wrap(text, f, W - 2 * M):
            d.text((M, y), line, font=f, fill="#FFFFFF")
            y += int(size * gap)
        return y

    y = para("Explora el mapa completo", 360, 84, bold=True, gap=1.12) + 40
    y = para("Cambia entre Medellín y Bogotá, entre apartamentos y casas, y acércate a tu barrio.", y, 40) + 70
    d.rounded_rectangle((M, y, M + 520, y + 100), radius=8, fill="#FFFFFF")
    f = _font(FONT_BOLD, 40)
    d.text((M + 260 - d.textlength("Enlace en la bio", font=f) / 2, y + 26), "Enlace en la bio", font=f, fill=BLUE)
    d.text((M, H - M - 40), "AldeaAI.co", font=_font(FONT_BOLD, 40), fill="#FFFFFF")
    logo_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                             "logos-aldeaai", "png", "aldeaai-vertical-blanco-calado.png")
    logo = Image.open(logo_path).convert("RGBA")
    logo = logo.resize((150, int(logo.height * 150 / logo.width)), Image.LANCZOS)
    img.paste(logo, (W - M - 150, H - M - logo.height + 10), logo)
    return img


VALLE = {"Medellín": (6.270, -75.600), "Itagüí": (6.172, -75.612), "Envigado": (6.150, -75.566),
         "Sabaneta": (6.150, -75.615), "La Estrella": (6.155, -75.645)}
BOGOTA = {"Suba": (4.761, -74.083), "Usaquén": (4.722, -74.018), "Engativá": (4.705, -74.110), "Fontibón": (4.672, -74.142),
          "Chapinero": (4.650, -74.047), "Teusaquillo": (4.630, -74.082), "Kennedy": (4.615, -74.150)}
# Medellín zoomed from Medellín to Sabaneta: Bello and Copacabana have too little data.
slides = [
    map_slide("valle_aburra", "apartamento", "Cuánto se pide por m² de apartamento en Medellín y alrededores",
              "apartamentos", 6.120, 6.300, -75.585, VALLE),
    map_slide("valle_aburra", "casa", "Cuánto se pide por m² de casa en Medellín y alrededores",
              "casas", 6.120, 6.300, -75.585, VALLE),
    map_slide("bogota", "apartamento", "Cuánto se pide por m² de apartamento en Bogotá",
              "apartamentos", 4.580, 4.775, -74.095, BOGOTA),
    closing_slide(),
]
CAPTION = ("¿Cuánto se pide por el m² de vivienda usada, zona por zona? Los mapas muestran el precio de oferta mediano "
           "por m² entre diciembre de 2025 y diciembre de 2026. Desliza para ver Medellín y alrededores (apartamentos y "
           "casas) y Bogotá.")
write_post(
    "2026-12-26-mapa-precios", "2026-12-26", slides,
    x_text=("Así se pidió el m² de vivienda usada, zona por zona, en Medellín y alrededores y en Bogotá entre "
            "diciembre de 2025 y diciembre de 2026. Precios de oferta, Aldea AI."),
    caption=CAPTION,
    source_line="Fuente: Aldea AI, precios de oferta de vivienda usada. Mapa: © colaboradores de OpenStreetMap.",
    campaign="mapa-precios", path="/mapa-de-precios",
)
# This post's last line invites to the map as well as to the estimate.
post_json = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scheduled", "2026-12-26-mapa-precios", "post.json")
with open(post_json, encoding="utf-8") as f:
    post = json.load(f)
post["instagram_caption"] = post["instagram_caption"].replace(
    "Calcula gratis el valor estimado de tu propiedad: enlace en la bio.",
    "Explora el mapa completo y calcula gratis el valor estimado de tu propiedad: enlace en la bio.")
with open(post_json, "w", encoding="utf-8") as f:
    json.dump(post, f, ensure_ascii=False, indent=2)
    f.write("\n")
