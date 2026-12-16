"""
First own-data posts (Aldea AI asking prices): 17 and 23 December 2026. Run from the repo root,
with aldea-avaluo checked out next to this repo:  python -m posts_src.propios_casas_2026_12

Figures come from aldea-avaluo/reports/market_report.json (aldea-market-report, as of Dec 2026,
old listings series, houses). The script refuses any figure or headline whose statistical check
failed: groups need 30 listings and a bootstrap interval within ±10%; "the highest" needs a 95%
bootstrap win over the runner-up; a one-year change must be significant in three windows.
"""
import json
import os

from posts_src.common import ROOT, write_post
from twitternews.data_post import bar_slide, es_number, line_slide, number_slide

REPORT = os.path.join(os.path.dirname(ROOT), "aldea-avaluo", "reports", "market_report.json")
OWN = "Fuente: Aldea AI, precios de oferta de vivienda usada. Cálculos y diseño: Aldea AI."
K = "Precio de oferta · Aldea AI"
NAMES = {"Itagui": "Itagüí"}

with open(REPORT, encoding="utf-8") as f:
    report = json.load(f)

pct = lambda v: es_number(v, 1) + "%"
mill = lambda v: es_number(v, 1) + " M"


def require(condition: bool, what: str) -> None:
    if not condition:
        raise SystemExit(f"statistical check failed: {what}")


# --- Thu 17 Dec: houses, asking price per m² by municipality, Valle de Aburrá ---
aburra = report["houses_price_per_m2_by_municipality"]["Valle de Aburrá"]
cells = aburra["cells"]
require(all(c["publishable"] for c in cells) and len(cells) >= 4, "municipality cells")
require(aburra["ranking"]["top_is_highest"] and cells[0]["name"] == "Envigado", "Envigado is the highest")
labels = [NAMES.get(c["name"], c["name"]) for c in cells]
values = [c["median"] / 1e6 for c in cells]
top, bottom = cells[0], cells[-1]
start, end = report["windows"]["levels"]
year = end[:4]
require(start.startswith(year), "level window is one calendar year")
pesos_m = lambda c: es_number(c["median"] / 1e6, 1)
write_post("2026-12-17-casas-municipio", "2026-12-17", [
    bar_slide(K, "Envigado, el municipio donde más se pide por m² de casa",
              labels, values, "Precio de oferta por m² (millones de $)", "Municipio", OWN,
              note=f"Casas usadas en venta en el Valle de Aburrá, {year}. Precio mediano por m².",
              highlight=["Envigado", "Medellín"], fmt=mill),
], x_text=(f"Envigado es el municipio del Valle de Aburrá donde más se pide por m² de casa usada: "
           f"{pesos_m(top)} millones en {year}. En Medellín, {pesos_m(cells[1])} millones; "
           f"en {NAMES.get(bottom['name'], bottom['name'])}, {pesos_m(bottom)} millones. Precios de oferta, Aldea AI."),
   caption=(f"¿Cuánto se pide por el m² de una casa usada en el Valle de Aburrá? En {year}, el precio de oferta "
            f"mediano fue de {pesos_m(top)} millones en Envigado, {pesos_m(cells[1])} millones en Medellín y "
            f"{pesos_m(bottom)} millones en {NAMES.get(bottom['name'], bottom['name'])}. "
            "Mostramos solo los municipios con suficientes casas publicadas."),
   source_line=OWN, campaign="casas_municipio_2026")

# --- Wed 23 Dec: Medellín houses, one year ---
med = report["change_1y"]["municipality"]["Medellín"]["casa"]
require(med["publishable"] and med["robust"] and med["statement"] == "subió", "Medellín houses change")
change = med["headline_change"] * 100
require(abs(med["index"][-1] - 100 - change) < 0.5, "chart end matches the headline")
quarters = ["IV\n2025", "I\n2026", "II\n2026", "III\n2026", "IV\n2026"]
require(med["quarters"] == ["2025-12", "2026-03", "2026-06", "2026-09", "2026-12"], "quarter labels")
write_post("2026-12-23-casas-medellin", "2026-12-23", [
    number_slide(K, "Las casas en Medellín, en un año", "+" + pct(change),
                 "Subió el precio de oferta por m² de las casas usadas en Medellín entre el último trimestre de "
                 "2025 y el de 2026, comparando casas parecidas.", OWN),
    line_slide(K, "El precio pedido por las casas en Medellín",
               {"Casas Medellín": (quarters, med["index"])}, "Trimestre", "Precio por m² (IV 2025 = 100)", OWN,
               note="Casas parecidas: el cálculo descuenta tamaño, estrato, antigüedad, baños y parqueaderos.",
               fmt=lambda v: es_number(v, 1)),
], x_text=(f"El precio de oferta por m² de las casas usadas en Medellín subió {pct(change)} en un año, "
           "comparando casas parecidas (último trimestre de 2025 frente al de 2026). Precios de oferta, Aldea AI."),
   caption=(f"Las casas usadas en Medellín se ofrecen {pct(change)} más caras por m² que hace un año. Comparamos "
            "casas parecidas en tamaño, estrato, antigüedad, baños y parqueaderos, para que el cambio no se deba "
            "a qué casas se publicaron. Último trimestre de 2025 frente al de 2026. Desliza para ver el trimestre a trimestre."),
   source_line=OWN, campaign="casas_medellin_2026")
