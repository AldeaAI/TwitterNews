"""
Own-data posts built on the new sweep (apartments): titles and figures come from
aldea-avaluo/reports/market_report.json ("sweep" section) and every headline claim is checked.

    python -m posts_src.propios_barrido --preview DIR
        renders every topic into DIR with a PRELIMINAR stamp, ignoring completeness, so the
        layouts can be reviewed while the sweep's first cycle is still running
    python -m posts_src.propios_barrido --queue TOPIC DATE
        writes scheduled/<DATE>-<TOPIC>/ only if the figure is complete and passed its checks

A topic refuses (Refused) when its checks fail; the titles adapt to what the numbers support
("el doble" only when the interval allows it, "en 5 de 6 estratos" rather than "en todos").
"""
import argparse
import json
import os
import sys

from PIL import ImageDraw

from posts_src.common import ROOT, write_post
from twitternews import data_post as dp
from twitternews.data_post import bar_slide, dumbbell_slide, es_number, number_slide, save, tiles_slide
from twitternews.image_post import FONT_BOLD, _font

REPORT = os.path.join(os.path.dirname(ROOT), "aldea-avaluo", "reports", "market_report.json")
OWN = "Fuente: Aldea AI, precios de oferta de vivienda usada. Cálculos y diseño: Aldea AI."
K = "Precio de oferta · Aldea AI"
NAMES = {"Itagui": "Itagüí", "Bogotá D.C.": "Bogotá"}
REGIONS = ("Bogotá", "Valle de Aburrá")
MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre"]


class Refused(Exception):
    pass


def require(ok: bool, what: str) -> None:
    if not ok:
        raise Refused(what)


def name(n: str) -> str:
    return NAMES.get(n, n)


def en(region: str, capital: bool = False) -> str:
    """ "en Bogotá", "en el Valle de Aburrá" """
    text = "en el Valle de Aburrá" if region == "Valle de Aburrá" else f"en {region}"
    return text[0].upper() + text[1:] if capital else text


def mill(v: float, decimals: int = 1) -> str:
    return es_number(v / 1e6, decimals)


def pct(v: float, decimals: int = 0) -> str:
    return es_number(100 * v, decimals) + "%"


def times_words(ratio: float, lo: float, hi: float) -> str:
    """How to say a ratio: "el doble" only if the interval includes 2, "casi el doble" if just under."""
    for k, word in ((3, "el triple"), (2, "el doble")):
        if lo <= k <= hi:
            return word
        if hi < k and ratio >= k - 0.2:
            return "casi " + word
    return f"{pct(ratio - 1)} más"


class Topics:
    def __init__(self, report: dict, preview: bool):
        self.r = report["sweep"]
        self.preview = preview
        month = int(self.r["as_of"][5:7])
        self.period = f"{MONTHS[month - 1]} {self.r['as_of'][:4]}"

    def complete(self, ok: bool, what: str) -> None:
        if not self.preview:
            require(ok, f"{what}: the sweep has not read every search behind it in full yet")

    # ---- levels by estrato (21 and 27 Jan)
    def estrato(self, region: str):
        res = self.r["apartments_by_estrato"][region]
        self.complete(res["complete"], f"estrato {region}")
        cells = sorted(res["cells"], key=lambda c: int(c["name"]))
        require(len(cells) >= 4, "fewer than four estratos passed")
        tb = res["top_over_bottom"]
        require(tb["significant"], "top/bottom estrato ratio")
        title = (f"{en(region, True)}, el precio de oferta por m² en estrato {tb['top']} fue "
                 f"{times_words(tb['ratio'], *tb['ci95'])} que en estrato {tb['bottom']}")
        slide = bar_slide(K, title, [f"Estrato {c['name']}" for c in cells], [c["median"] / 1e6 for c in cells],
                          "Precio de oferta por m² (millones de $)", "Estrato", OWN,
                          note=f"Apartamentos usados en venta {en(region)}, {self.period}. Precio mediano por m².",
                          fmt=lambda v: es_number(v, 1) + " M")
        x = (f"{en(region, True)}, el precio de oferta por m² de un apartamento usado fue de {mill(cells[-1]['median'])} "
             f"millones en estrato {tb['top']} y de {mill(cells[0]['median'])} millones en estrato {tb['bottom']} ({self.period}). "
             "Precios de oferta, Aldea AI.")
        cap = (f"Precio de oferta mediano por m² de los apartamentos usados {en(region)}, por estrato, {self.period}. "
               "Mostramos solo los estratos con suficientes apartamentos publicados.")
        return [slide], x, cap

    # ---- report cover (26 Jan)
    def informe(self, house_changes: dict):
        lv = self.r["levels"]
        tiles = []
        for group, label in (("apartamento", "Apartamentos"), ("casa", "Casas")):
            for region in REGIONS:
                res = lv[region][group]
                self.complete(res["complete"], f"level {region} {group}")
                require(res["cells"], f"level {region} {group}")
                line = f"Nivel de {self.period}"
                if group == "casa":
                    ch = house_changes.get(region)
                    if ch and ch.get("robust"):
                        line = f"{'+' if ch['headline_change'] > 0 else ''}{pct(ch['headline_change'], 1)} en un año"
                    elif ch:
                        line = "Se mantuvo estable en un año"
                tiles.append((f"{label} {region}", mill(res["cells"][0]["median"]) + " M", line))
        cover = tiles_slide(f"Informe Aldea de precios de oferta · {self.period}", "Precios de oferta de la vivienda usada",
                            tiles, "Precio de oferta mediano por m², en millones de pesos. Informe completo en AldeaAI.co/informe.", OWN)
        mun = self.r["apartments_by_municipality"]
        self.complete(mun["complete"], "municipalities")
        cells = mun["cells"]
        bars = bar_slide(f"Informe Aldea · {self.period}", "Apartamentos: precio de oferta por m² por municipio",
                         [name(c["name"]) for c in cells], [c["median"] / 1e6 for c in cells],
                         "Precio de oferta por m² (millones de $)", "Municipio", OWN,
                         note=f"Apartamentos usados en venta, {self.period}. Precio mediano por m².",
                         highlight=["Bogotá", "Medellín"], fmt=lambda v: es_number(v, 1) + " M")
        a_b, a_v = lv["Bogotá"]["apartamento"]["cells"][0]["median"], lv["Valle de Aburrá"]["apartamento"]["cells"][0]["median"]
        x = (f"Informe Aldea de precios de oferta, {self.period}: el precio de oferta por m² de un apartamento usado fue de {mill(a_b)} "
             f"millones en Bogotá y de {mill(a_v)} millones en el Valle de Aburrá. Informe completo en nuestro perfil.")
        cap = (f"Nuestro primer informe de precios de oferta: los precios de oferta de la vivienda usada en Bogotá y el "
               f"Valle de Aburrá, {self.period}. Desliza para ver cada municipio. Informe completo: enlace en la bio.")
        return [cover, bars], x, cap

    # ---- one more bedroom (2 Feb)
    def alcobas(self, region: str = "Valle de Aburrá"):
        res = self.r["bedrooms"][region]
        self.complete(res["complete"], "bedrooms")
        step = res["steps"].get("2->3")
        require(step and step["significant"], "2→3 bedrooms difference")
        cells = sorted(res["cells"], key=lambda c: int(c["name"]))
        labels = [f"{c['name']} alcoba{'s' if c['name'] != '1' else ''}" for c in cells]
        title = f"Pasar de 2 a 3 alcobas sube el precio de oferta en {mill(step['difference'], 0)} millones"
        slide = bar_slide(K, title, labels, [c["median"] / 1e6 for c in cells], "Precio de oferta (millones de $)",
                          "Alcobas", OWN, note=f"Apartamentos usados en venta {en(region)}, {self.period}. Precio mediano.",
                          highlight=["2 alcobas", "3 alcobas"], fmt=lambda v: es_number(v, 0) + " M")
        x = (f"{en(region, True)}, el precio de oferta mediano de un apartamento usado de 3 alcobas fue {mill(step['difference'], 0)} "
             f"millones más alto que el de uno de 2 ({self.period}). Precios de oferta, Aldea AI.")
        cap = f"Precio de oferta mediano de los apartamentos usados {en(region)} según el número de alcobas, {self.period}."
        return [slide], x, cap

    # ---- what the budget buys (9 Feb)
    def presupuesto(self):
        res = self.r["area_for_budget"]
        self.complete(res["complete"], "budget")
        lo = res["largest_over_smallest"]
        require(lo["significant"] and len(res["cells"]) >= 4, "largest/smallest area")
        budget = mill(res["budget"], 0)
        cells = res["cells"]
        title = (f"Con {budget} millones, en {name(lo['largest'])} se compra {times_words(lo['ratio'], *lo['ci95'])} "
                 f"de espacio que en {name(lo['smallest'])}")
        title = title.replace("el doble de espacio", "el doble del espacio").replace("el triple de espacio", "el triple del espacio")
        slide = bar_slide(K, title, [name(c["name"]) for c in cells], [c["median"] for c in cells], "Área típica (m²)",
                          "Municipio", OWN, note=f"Apartamentos usados ofrecidos por {budget} millones (±10%), {self.period}.",
                          highlight=[name(lo["largest"]), name(lo["smallest"])], fmt=lambda v: es_number(v, 0) + " m²")
        x = (f"Con {budget} millones se ofrecen apartamentos usados de {es_number(cells[0]['median'], 0)} m² en "
             f"{name(cells[0]['name'])} y de {es_number(cells[-1]['median'], 0)} m² en {name(cells[-1]['name'])} "
             f"({self.period}). Precios de oferta, Aldea AI.")
        cap = f"Área típica de los apartamentos usados que se ofrecen por unos {budget} millones en cada municipio, {self.period}."
        return [slide], x, cap

    # ---- barrios (10 Feb Medellín, 16 Feb Bogotá, 23 Mar the rest)
    def barrios(self, municipality: str):
        res = self.r["barrios"].get(municipality)
        require(res is not None, f"no barrio of {municipality} passed")
        self.complete(res["complete"], f"barrios {municipality}")
        cells = res["cells"]
        require(len(cells) >= 5, f"fewer than five barrios of {municipality} passed")
        title = f"Los {len(cells)} barrios de {name(municipality)} con el precio de oferta por m² más alto"
        slide = bar_slide(K, title, [c["display"] for c in cells], [c["median"] / 1e6 for c in cells],
                          "Precio de oferta por m² (millones de $)", "Barrio o sector", OWN,
                          note=f"Apartamentos usados en venta, {self.period}. Precio mediano por m².",
                          fmt=lambda v: es_number(v, 1) + " M")
        x = (f"Los barrios de {name(municipality)} con el precio de oferta por m² de apartamento usado más alto: {cells[0]['display']} "
             f"({mill(cells[0]['median'])} millones), {cells[1]['display']} y {cells[2]['display']}. Precios de oferta, Aldea AI.")
        cap = (f"Barrios y sectores de {name(municipality)} con el precio de oferta por m² más alto, apartamentos usados, "
               f"{self.period}. Solo barrios con suficientes apartamentos publicados.")
        return [slide], x, cap

    # ---- localidades (Bogotá) and comunas (Medellín) (9 and 30 Mar)
    def zonas(self, municipality: str):
        res = self.r.get("apartments_by_area", {}).get(municipality)
        require(res is not None, f"no area figure for {municipality}")
        self.complete(res["complete"], f"areas {municipality}")
        require(res["placed_share"] >= 0.8, f"only {res['placed_share']:.0%} of {municipality} listings placed")
        cells = res["cells"]
        require(len(cells) >= 5, f"fewer than five areas of {municipality} passed")
        kind = res["kind"]
        kinds = "localidades" if kind == "localidad" else "comunas"
        rank = res["ranking"]
        top = cells[0]["name"]
        if rank["top_is_highest"]:
            title = f"{top}, la {kind} de {name(municipality)} con el precio de oferta por m² más alto"
        else:
            title = f"Las {kinds} de {name(municipality)} con el precio de oferta por m² más alto"
        note = f"Apartamentos usados en venta, {self.period}. Precio mediano por m². Solo {kinds} con suficientes apartamentos."
        slide = bar_slide(K, title, [c["name"] for c in cells], [c["median"] / 1e6 for c in cells],
                          "Precio de oferta por m² (millones de $)", "Localidad" if kind == "localidad" else "Comuna o corregimiento", OWN,
                          note=note, fmt=lambda v: es_number(v, 1) + " M")
        lead = (f"{top} fue la {kind} de {name(municipality)} donde más se pidió" if rank["top_is_highest"]
                else f"{top} y {cells[1]['name']} fueron las {kinds} de {name(municipality)} donde más se pidió")
        x = f"{lead} por m² de apartamento usado ({mill(cells[0]['median'])} millones"
        x += ")." if rank["top_is_highest"] else f" y {mill(cells[1]['median'])} millones)."
        if rank["bottom_is_lowest"]:
            x += f" La de menor precio, entre las que tienen suficientes datos: {cells[-1]['name']}."
        x += " Precios de oferta, Aldea AI."
        cap = (f"Precio de oferta por m² de apartamento usado en las {kinds} de {name(municipality)}, {self.period}. "
               f"Solo {kinds} con suficientes apartamentos publicados.")
        return [slide], x, cap

    # ---- parking (23 Feb)
    def parqueadero(self):
        eff = {r: self.r["premiums"][r]["effects"]["parking_1"] for r in REGIONS}
        for r in REGIONS:
            self.complete(self.r["premiums"][r]["complete"], f"premiums {r}")
            require(eff[r]["publishable"] and eff[r]["significant"], f"parking premium {r}")
        main, other = "Valle de Aburrá", "Bogotá"
        big = number_slide(K, "Un parqueadero sube el precio de oferta",
                           f"+{mill(eff[main]['pesos_at_typical_price'], 0)} M",
                           f"Es lo que sube el precio de oferta de un apartamento usado típico con un parqueadero en el Valle de "
                           f"Aburrá frente a uno parecido sin parqueadero (mismo tamaño, estrato, antigüedad y barrio): "
                           f"{pct(eff[main]['premium'])} del precio. En Bogotá, {mill(eff[other]['pesos_at_typical_price'], 0)} "
                           f"millones ({pct(eff[other]['premium'])}).", OWN)
        x = (f"Un parqueadero sube {pct(eff[main]['premium'])} el precio de oferta de un apartamento usado en el Valle "
             f"de Aburrá y {pct(eff[other]['premium'])} en Bogotá, frente a uno parecido sin parqueadero ({self.period}). "
             "Precios de oferta, Aldea AI.")
        cap = ("Cuánto sube el precio de oferta de un apartamento usado con parqueadero, comparando apartamentos parecidos en tamaño, "
               f"estrato, antigüedad y barrio. {self.period.capitalize()}.")
        return [big], x, cap

    # ---- building age (2 Mar)
    def antiguedad(self, region: str = "Valle de Aburrá"):
        prem = self.r["premiums"][region]
        self.complete(prem["complete"], f"premiums {region}")
        bands = [("age_0-5", "Menos de 5 años"), ("age_5-10", "5 a 10 años"), ("age_10-20", "10 a 20 años")]
        new = prem["effects"]["age_0-5"]
        require(new["publishable"] and new["significant"], "age premium")
        labels = [label for key, label in bands if prem["effects"][key]["publishable"]] + ["Más de 20 años"]
        values = [100 * prem["effects"][key]["premium"] for key, _ in bands if prem["effects"][key]["publishable"]] + [0.0]
        title = f"Un apartamento de menos de 5 años tuvo un precio de oferta {pct(new['premium'])} más alto que uno parecido de más de 20"
        slide = bar_slide(K, title, labels, values, "Precio frente a más de 20 años (%)",
                          "Antigüedad del edificio", OWN,
                          note=f"Apartamentos usados en venta {en(region)}, {self.period}. Mismo tamaño, estrato y barrio.",
                          highlight=["Menos de 5 años"], fmt=lambda v: es_number(v, 0) + "%")
        x = (f"{en(region, True)}, un apartamento usado de menos de 5 años tuvo un precio de oferta {pct(new['premium'])} más alto que uno "
             f"parecido de más de 20 ({self.period}). Precios de oferta, Aldea AI.")
        cap = ("Cuánto cambia el precio de oferta de un apartamento según la antigüedad del edificio, comparando apartamentos parecidos "
               f"en tamaño, estrato y barrio. {region}, {self.period}.")
        return [slide], x, cap

    # ---- admin fee (9 Mar)
    def administracion(self):
        slides, lines = [], []
        for region in REGIONS:
            res = self.r["admin_per_m2_by_estrato"][region]
            self.complete(res["complete"], f"admin {region}")
            cells = sorted(res["cells"], key=lambda c: int(c["name"]))
            require(len(cells) >= 4, f"admin estratos {region}")
            slides.append(bar_slide(K, f"Administración por m² según estrato {en(region)}",
                                    [f"Estrato {c['name']}" for c in cells], [c["median"] for c in cells],
                                    "Administración mensual por m² ($)", "Estrato", OWN,
                                    note=f"Apartamentos usados en venta, {self.period}. Cuota mediana por m².",
                                    fmt=lambda v: "$" + es_number(v, 0)))
            lines.append(f"{en(region, True)}: ${es_number(cells[0]['median'], 0)} por m² en estrato {cells[0]['name']} y "
                         f"${es_number(cells[-1]['median'], 0)} en estrato {cells[-1]['name']}")
        x = "Cuota de administración mensual por m² de los apartamentos usados en venta. " + "; ".join(lines) + "."
        cap = f"Cuánto se paga de administración por m² según el estrato, {self.period}. Desliza para ver la otra ciudad."
        return slides, x[:280], cap

    # ---- Bogotá against the Valle de Aburrá (16 Mar)
    def bogota_vs_aburra(self):
        res = self.r["bogota_vs_aburra_by_estrato"]
        self.complete(res["complete"], "Bogotá vs Valle de Aburrá")
        est = res["estratos"]
        require(len(est) >= 4, "fewer than four estratos in both")
        cheaper = [e for e, v in est.items() if v["aburra_over_bogota"]["significant"] and v["aburra_over_bogota"]["ratio"] < 1]
        dearer = [e for e, v in est.items() if v["aburra_over_bogota"]["significant"] and v["aburra_over_bogota"]["ratio"] > 1]
        require(len(cheaper) + len(dearer) > 0, "no estrato differs")
        side, count = ("más bajo", len(cheaper)) if len(cheaper) >= len(dearer) else ("más alto", len(dearer))
        when = "En todos los estratos" if count == len(est) else f"En {count} de {len(est)} estratos"
        title = f"{when}, el precio de oferta por m² fue {side} en el Valle de Aburrá que en Bogotá"
        keys = sorted(est, key=int)
        slide = dumbbell_slide(K, title, [f"Estrato {e}" for e in keys], [est[e]["valle_aburra"] / 1e6 for e in keys],
                               [est[e]["bogota"] / 1e6 for e in keys], "Valle de Aburrá", "Bogotá",
                               "Precio de oferta por m² (millones de $)", "Estrato", OWN,
                               note=f"Apartamentos usados en venta, {self.period}. Precio mediano por m².")
        x = (f"{when}, el precio de oferta por m² de un apartamento usado fue {side} en el Valle de Aburrá que en Bogotá ({self.period}). "
             "Precios de oferta, Aldea AI.")
        cap = f"Precio de oferta por m² de los apartamentos usados, estrato por estrato: Bogotá frente al Valle de Aburrá, {self.period}."
        return [slide], x, cap


def stamp(img):
    d = ImageDraw.Draw(img)
    f = _font(FONT_BOLD, 22)
    text = "PRELIMINAR · el barrido no ha terminado"
    w = d.textlength(text, font=f)
    x1, y1 = dp.W - dp.M, dp.M - 36
    d.rounded_rectangle((x1 - w - 28, y1 - 6, x1, y1 + 34), radius=8, outline=dp.MUTED, width=2, fill="#F3F4F6")
    d.text((x1 - w - 14, y1), text, font=f, fill=dp.MUTED)
    return img


def all_topics(t: Topics, report: dict):
    house = {"Bogotá": report["change_1y"]["region"].get("Bogotá", {}).get("casa"),
             "Valle de Aburrá": report["change_1y"]["region"].get("Valle de Aburrá", {}).get("casa")}
    return {
        "estrato-bogota": lambda: t.estrato("Bogotá"),
        "informe": lambda: t.informe(house),
        "estrato-aburra": lambda: t.estrato("Valle de Aburrá"),
        "alcobas": t.alcobas,
        "presupuesto": t.presupuesto,
        "barrios-medellin": lambda: t.barrios("Medellín"),
        "barrios-bogota": lambda: t.barrios("Bogotá D.C."),
        "parqueadero": t.parqueadero,
        "antiguedad": t.antiguedad,
        "administracion": t.administracion,
        "bogota-vs-aburra": t.bogota_vs_aburra,
        "barrios-envigado": lambda: t.barrios("Envigado"),
        "barrios-sabaneta": lambda: t.barrios("Sabaneta"),
        "localidades-bogota": lambda: t.zonas("Bogotá D.C."),
        "comunas-medellin": lambda: t.zonas("Medellín"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", metavar="DIR")
    ap.add_argument("--queue", nargs=2, metavar=("TOPIC", "DATE"))
    args = ap.parse_args()
    with open(REPORT, encoding="utf-8") as f:
        report = json.load(f)
    t = Topics(report, preview=bool(args.preview))
    topics = all_topics(t, report)
    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        for slug, make in topics.items():
            try:
                slides, x, cap = make()
            except Refused as e:
                print(f"{slug}: refused ({e})")
                continue
            for i, s in enumerate(slides, 1):
                save(stamp(s), os.path.join(args.preview, f"{slug}-{i}.jpg"))
            print(f"{slug}: {len(slides)} image(s) · X {len(x)} chars")
    elif args.queue:
        slug, day = args.queue
        try:
            slides, x, cap = topics[slug]()
        except Refused as e:
            sys.exit(f"{slug}: refused ({e})")
        write_post(f"{day}-{slug}", day, slides, x, cap, OWN, campaign=f"{slug.replace('-', '_')}_{day[:7]}")
    else:
        ap.error("give --preview DIR or --queue TOPIC DATE")


if __name__ == "__main__":
    main()
