"""
Own-data posts on houses for Sat 2 and Fri 8 January 2027. Run from the repo root, with aldea-avaluo checked out
next to this repo:
    python -m posts_src.casas_atributos_2027_01
Writes the images and post.json of each post into scheduled/, where the workflow publishes them.

Source: aldea-avaluo data/processed (old listings series), usable houses active in 2026, asking price per m².
Similar houses: a regression of log price per m² on estrato, municipio and log area, plus the attribute, with
HC1 (robust) standard errors, one region at a time. A figure is published only if at least 30 houses have the
attribute and 30 do not, its 95% interval excludes zero, and the interval's half-width is at most 10 points.
"""
import os
import sys

import numpy as np
import pandas as pd

from posts_src.common import ROOT, write_post
from twitternews.data_post import bar_slide, es_number, number_slide

AV = os.path.join(os.path.dirname(ROOT), "aldea-avaluo")
sys.path.insert(0, os.path.join(AV, "src"))
from aldea_avaluo.market_report import _ols_hc1  # noqa: E402

OWN = "Fuente: Aldea AI, precios de oferta de vivienda usada. Cálculos y diseño: Aldea AI."
K = "Precio de oferta · Aldea AI"
NOTE = "Casas usadas en venta en 2026, comparadas con otras del mismo municipio, estrato y tamaño."


def require(ok: bool, what: str) -> None:
    if not ok:
        raise SystemExit(f"statistical check failed: {what}")


listings = pd.read_parquet(os.path.join(AV, "data", "processed", "listings.parquet"))
houses = listings[listings["usable"] & (listings["property_group"] == "casa")].dropna(subset=["stratum"]).copy()
houses = houses[(pd.to_datetime(houses["last_seen"]) >= "2026-01-01")
                & (pd.to_datetime(houses["first_seen"]) <= "2026-12-31")
                & houses["region"].isin(["bogota", "valle_aburra"])]


def effect(part: pd.DataFrame, flags: dict[str, pd.Series], name: str) -> float:
    """Percent difference in price per m² for `name`, holding estrato, municipio, area and the other flags fixed."""
    X = pd.get_dummies(part[["stratum", "municipality"]].astype(str), drop_first=True).astype(float)
    X["log_area"] = np.log(part["area_m2"].to_numpy(float))
    for k, v in flags.items():
        X[k] = v.astype(float)
    X.insert(0, "const", 1.0)
    beta, cov = _ols_hc1(X.to_numpy(float), np.log(part["price_per_m2"].to_numpy(float)))
    i = X.columns.get_loc(name)
    b, se = beta[i], np.sqrt(cov[i, i])
    lo, hi = np.exp(b - 1.96 * se) - 1, np.exp(b + 1.96 * se) - 1
    n_yes = int(flags[name].sum())
    require(n_yes >= 30 and len(part) - n_yes >= 30, f"{name}: 30 houses on each side")
    require(lo > 0 or hi < 0, f"{name}: interval excludes zero ({lo:+.3f}, {hi:+.3f})")
    require((hi - lo) / 2 <= 0.10, f"{name}: interval half-width ({lo:+.3f}, {hi:+.3f})")
    print(f"{name}: {np.exp(b) - 1:+.3f} [{lo:+.3f}, {hi:+.3f}], {n_yes} of {len(part)}")
    return float(np.exp(b) - 1)


# --- Sat 2 Jan: parking, Valle de Aburrá ---
valle = houses[houses["region"] == "valle_aburra"]
parking = effect(valle, {"parqueadero": valle["garages"].fillna(0) > 0}, "parqueadero")
require(parking > 0, "parking adds")
p = round(parking * 100)
write_post("2027-01-02-casas-parqueadero", "2027-01-02", [
    number_slide(K, f"En el Valle de Aburrá, una casa con parqueadero tuvo un precio de oferta por m² {p}% más alto "
                    "que una parecida sin él", f"+{p}%", NOTE, OWN)],
    x_text=(f"En el Valle de Aburrá, una casa usada con parqueadero tuvo en 2026 un precio de oferta por m² {p}% más "
            "alto que una parecida sin parqueadero (mismo municipio, estrato y tamaño). Precios de oferta, Aldea AI."),
    caption=(f"Cuánto pesa el parqueadero en el precio de una casa. En el Valle de Aburrá, las casas usadas con "
             f"parqueadero tuvieron en 2026 un precio de oferta por m² {p}% más alto que casas parecidas sin él: del "
             "mismo municipio, el mismo estrato y un tamaño similar."),
    source_line=OWN, campaign="casas_parqueadero_2026")

# --- Fri 8 Jan: houses over 20 years old, both regions ---
houses = houses[houses["built_time"].notna() & (houses["built_time"] != "Remodelado")]
REGION = {"valle_aburra": "Valle de Aburrá", "bogota": "Bogotá"}
older = {}
for region, part in houses.groupby("region"):
    flags = {"nueva": part["built_time"] == "Entre 0 y 5 años", "vieja": part["built_time"] == "Más de 20 años"}
    older[REGION[region]] = effect(part, flags, "vieja")
    require(older[REGION[region]] < 0, f"{region}: older houses priced lower")
low = {k: -v * 100 for k, v in older.items()}
a, b = round(min(low.values())), round(max(low.values()))
span = f"{a}%" if a == b else f"entre {a}% y {b}%"
write_post("2027-01-08-casas-antiguedad", "2027-01-08", [
    bar_slide(K, f"Una casa de más de 20 años tuvo un precio de oferta por m² {span} más bajo que una parecida de "
                 "5 a 20 años", list(low), list(low.values()), "Diferencia en el precio por m² (%)", "Región", OWN,
              note=NOTE, fmt=lambda v: es_number(v, 1) + "%")],
    x_text=(f"En 2026, una casa usada de más de 20 años tuvo un precio de oferta por m² "
            f"{es_number(low['Valle de Aburrá'], 1)}% más bajo que una parecida de 5 a 20 años en el Valle de Aburrá, y "
            f"{es_number(low['Bogotá'], 1)}% más bajo en Bogotá (mismo municipio, estrato y tamaño). Precios de oferta, "
            "Aldea AI."),
    caption=(f"Cuánto pesa la edad de una casa en su precio. Comparada con una casa parecida de 5 a 20 años, una de "
             f"más de 20 años tuvo en 2026 un precio de oferta por m² {es_number(low['Valle de Aburrá'], 1)}% más bajo "
             f"en el Valle de Aburrá y {es_number(low['Bogotá'], 1)}% más bajo en Bogotá. Parecida: del mismo "
             "municipio, el mismo estrato y un tamaño similar."),
    source_line=OWN, campaign="casas_antiguedad_2026")
