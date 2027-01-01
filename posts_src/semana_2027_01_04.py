"""
Data posts for 6, 7 and 13 January 2027. Run from the repo root, with aldea-avaluo checked out next to this repo:
    python -m posts_src.semana_2027_01_04
Writes the images and post.json of each post into scheduled/, where the workflow publishes them.

Sources:
- Superintendencia Financiera, datos.gov.co qzsc-9esp (downloaded 1 Jan 2027, weeks up to 18 Dec 2026), CC BY-SA 4.0:
  "Adquisición de vivienda vis / no vis (colocación en pesos)", monthly average of tasa_efectiva_promedio weighted
  by montos_desembolsados (same method as the 16 Dec post; it reproduces November's 15,33 / 14,26 exactly).
  Dec 2025 - Nov 2026 as published on 16 Dec (posts_src/semana_2026_12_14.py).
- Houses: aldea-avaluo data/processed (old listings series), usable houses active in 2026, asking price per m².
  Checks (aldea_avaluo.market_report rules): 30 listings and a bootstrap interval within ±10% per estrato; every
  estrato above the one below it in 95% of the draws; a ratio in a title only with its interval; a region gap only
  if it holds in 95% of the draws in every estrato shown.
"""
import os
import sys

import numpy as np
import pandas as pd

from posts_src.common import ROOT, write_post
from twitternews.data_post import bar_slide, dumbbell_slide, es_number, line_slide, number_slide

AV = os.path.join(os.path.dirname(ROOT), "aldea-avaluo")
sys.path.insert(0, os.path.join(AV, "src"))
from aldea_avaluo.market_report import CLAIM_PROB, SEED, _bootstrap_medians, level_cells  # noqa: E402

pct = lambda v, d=1: es_number(v, d) + "%"
mill = lambda v: es_number(v, 1) + " M"


def require(ok: bool, what: str) -> None:
    if not ok:
        raise SystemExit(f"statistical check failed: {what}")


# --- Wed 6 Jan: mortgage rates, December 2026 ---
SFC = ("Fuente: Superintendencia Financiera de Colombia, datos.gov.co (CC BY-SA 4.0): créditos para compra de vivienda "
       "en pesos, tasa efectiva anual promedio ponderada por monto. Cálculos y diseño: Aldea AI.")
months = ["dic 2025", "ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic 2026"]
novis = [12.94, 13.00, 13.51, 13.88, 14.31, 14.74, 15.10, 15.21, 15.37, 15.46, 15.39, 15.33, 15.36]
vis = [12.42, 12.43, 12.88, 13.23, 13.48, 13.68, 14.14, 14.19, 14.31, 14.39, 14.27, 14.26, 14.39]
up_novis, up_vis = novis[-1] - novis[0], vis[-1] - vis[0]


def cuota(principal: float, ea: float, years: int = 20) -> float:
    """Fixed monthly payment in pesos for an effective annual rate `ea` (%)."""
    i = (1 + ea / 100) ** (1 / 12) - 1
    return principal * i / (1 - (1 + i) ** -(years * 12))


before, after = cuota(200e6, novis[0]), cuota(200e6, novis[-1])
diff_mil = round((after - before) / 1e3)
pesos = lambda v: "$" + es_number(round(v / 1e3) * 1e3, 0)
write_post("2027-01-06-tasas", "2027-01-06", [
    line_slide("Datos oficiales · Crédito de vivienda",
               f"La tasa hipotecaria no VIS terminó 2026 {es_number(up_novis, 1)} puntos más alta que un año antes",
               {"No VIS": (months, novis), "VIS": (months, vis)}, "Mes de desembolso", "Tasa efectiva anual (%)",
               SFC, fmt=lambda v: es_number(v, 1), percent=True),
    number_slide("Datos oficiales · Crédito de vivienda", "Cuánto más se paga cada mes por la subida de las tasas",
                 f"+${diff_mil} mil",
                 f"Cuota mensual de un crédito de $200 millones a 20 años: {pesos(before)} con la tasa no VIS de "
                 f"diciembre de 2025 ({pct(novis[0])}) y {pesos(after)} con la de diciembre de 2026 ({pct(novis[-1])}). "
                 "Cuota fija en pesos, sin seguros.", SFC),
], x_text=(f"La tasa promedio de los créditos de vivienda no VIS pasó de {pct(novis[0])} en diciembre de 2025 a "
           f"{pct(novis[-1])} en diciembre de 2026; la VIS, de {pct(vis[0])} a {pct(vis[-1])}. En un crédito de "
           f"$200 millones a 20 años son ${diff_mil} mil más al mes."),
   caption=(f"La tasa promedio de los créditos para comprar vivienda no VIS pasó de {pct(novis[0])} en diciembre de "
            f"2025 a {pct(novis[-1])} en diciembre de 2026; la de vivienda VIS, de {pct(vis[0])} a {pct(vis[-1])}. "
            f"Desde julio se mantuvo cerca de ese nivel. Para un crédito de $200 millones a 20 años, la cuota mensual "
            f"subió ${diff_mil} mil: de {pesos(before)} a {pesos(after)}. Diciembre de 2026: desembolsos hasta el 18."),
   source_line="Fuente: Superintendencia Financiera de Colombia, datos.gov.co (CC BY-SA 4.0). Cálculos: Aldea AI.",
   campaign="tasas_dic_2026")

# --- Houses by estrato, 2026 (old listings series) ---
OWN = "Fuente: Aldea AI, precios de oferta de vivienda usada. Cálculos y diseño: Aldea AI."
K = "Precio de oferta · Aldea AI"
listings = pd.read_parquet(os.path.join(AV, "data", "processed", "listings.parquet"))
houses = listings[listings["usable"] & (listings["property_group"] == "casa")].dropna(subset=["stratum"]).copy()
houses = houses[(pd.to_datetime(houses["last_seen"]) >= "2026-01-01") & (pd.to_datetime(houses["first_seen"]) <= "2026-12-31")]
houses["estrato"] = houses["stratum"].astype(int)
REGION = {"bogota": "Bogotá", "valle_aburra": "el Valle de Aburrá"}
levels, draws = {}, {}
rng = np.random.default_rng(SEED)
for region, part in houses.groupby("region"):
    if region not in REGION:
        continue
    cells = {int(c["name"]): c for c in level_cells(part, "estrato")["cells"]}
    levels[region] = cells
    for e in cells:
        draws[(region, e)] = _bootstrap_medians(part.loc[part["estrato"] == e, "price_per_m2"].to_numpy(float), rng)


def estrato_slide(region: str):
    cells = levels[region]
    keys = sorted(cells)
    require(len(keys) >= 4 and keys == list(range(keys[0], keys[-1] + 1)), f"{region}: four consecutive estratos")
    for a, b in zip(keys, keys[1:]):
        require(np.mean(draws[(region, b)] > draws[(region, a)]) >= CLAIM_PROB, f"{region}: estrato {b} above {a}")
    low, high = (3, 6) if 3 in cells else (keys[0], keys[-1])
    ratio = cells[high]["median"] / cells[low]["median"]
    lo, hi = np.percentile(draws[(region, high)] / draws[(region, low)], [2.5, 97.5])
    require(lo > 1 and hi - lo < 0.4, f"{region}: estrato {high} over {low} interval")
    more = round((ratio - 1) * 100)
    name = REGION[region]
    title = f"En {name}, el precio de oferta por m² de casa fue {more}% más alto en estrato {high} que en {low}"
    slide = bar_slide(K, title, [f"Estrato {e}" for e in reversed(keys)], [cells[e]["median"] / 1e6 for e in reversed(keys)],
                      "Precio de oferta por m² (millones de $)", "Estrato", OWN,
                      note=f"Casas usadas en venta, {name.removeprefix('el ')}, 2026. Precio mediano por m².",
                      highlight=[f"Estrato {low}", f"Estrato {high}"], fmt=mill)
    return slide, more, (low, high), cells


valle, more_v, (lo_v, hi_v), cv = estrato_slide("valle_aburra")
bog, more_b, (lo_b, hi_b), cb = estrato_slide("bogota")
m = lambda cells, e: es_number(cells[e]["median"] / 1e6, 1)
write_post("2027-01-07-casas-estrato", "2027-01-07", [valle, bog],
           x_text=(f"En 2026, el m² de una casa usada de estrato {hi_v} tuvo un precio de oferta {more_v}% más alto que "
                   f"uno de estrato {lo_v} en el Valle de Aburrá ({m(cv, hi_v)} frente a {m(cv, lo_v)} millones) y "
                   f"{more_b}% más alto en Bogotá ({m(cb, hi_b)} frente a {m(cb, lo_b)} millones). Precios de oferta, Aldea AI."),
           caption=(f"Cuánto cambia el precio de oferta por m² de una casa usada según el estrato. En el Valle de Aburrá "
                    f"fue de {m(cv, lo_v)} millones en estrato {lo_v} y {m(cv, hi_v)} millones en estrato {hi_v}; en "
                    f"Bogotá, de {m(cb, lo_b)} a {m(cb, hi_b)} millones. Cada estrato estuvo por encima del anterior. "
                    "Casas en venta en 2026. Desliza para ver Bogotá."),
           source_line=OWN, campaign="casas_estrato_2026")

# --- Wed 13 Jan: houses, Valle de Aburrá vs Bogotá, estrato by estrato ---
common = sorted(set(levels["valle_aburra"]) & set(levels["bogota"]))
require(len(common) >= 4, "four estratos in both regions")
gaps = {}
for e in common:
    r = draws[("valle_aburra", e)] / draws[("bogota", e)]
    require(np.mean(r > 1) >= CLAIM_PROB, f"estrato {e}: Valle above Bogotá")
    gaps[e] = levels["valle_aburra"][e]["median"] / levels["bogota"][e]["median"] - 1
lo_gap, hi_gap = round(min(gaps.values()) * 100), round(max(gaps.values()) * 100)
vs = dumbbell_slide(K, "En cada estrato, el m² de casa tuvo un precio de oferta más alto en el Valle de Aburrá que en Bogotá",
                    [f"Estrato {e}" for e in common], [levels["valle_aburra"][e]["median"] / 1e6 for e in common],
                    [levels["bogota"][e]["median"] / 1e6 for e in common], "Valle de Aburrá", "Bogotá",
                    "Precio de oferta por m² (millones de $)", "Estrato", OWN,
                    note="Casas usadas en venta, 2026. Precio mediano por m².")
write_post("2027-01-13-casas-valle-bogota", "2027-01-13", [vs],
           x_text=(f"En 2026, el precio de oferta por m² de una casa usada fue entre {lo_gap}% y {hi_gap}% más alto en el "
                   f"Valle de Aburrá que en Bogotá, en cada estrato del {common[0]} al {common[-1]}. Precios de oferta, Aldea AI."),
           caption=(f"Una casa usada en el Valle de Aburrá tuvo un precio de oferta por m² más alto que una del mismo "
                    f"estrato en Bogotá: entre {lo_gap}% y {hi_gap}% más, en los estratos {common[0]} a {common[-1]}. "
                    f"En estrato {common[-1]}, {es_number(levels['valle_aburra'][common[-1]]['median'] / 1e6, 1)} millones "
                    f"frente a {es_number(levels['bogota'][common[-1]]['median'] / 1e6, 1)} millones. Casas en venta en 2026."),
           source_line=OWN, campaign="casas_valle_bogota_2026")
