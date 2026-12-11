"""
Data posts for 11, 15 and 16 December 2026. Run from the repo root:  python -m posts_src.semana_2026_12_14
Writes the images and post.json of each post into scheduled/, where the workflow publishes them.

Sources (downloaded 11 Dec 2026):
- DANE, IPC noviembre 2026, boletín técnico (7 dic 2026): annual change Nov 2025 - Nov 2026,
  Cuadro 6 and section 3.1: total 6,62; arriendo efectivo 5,30; servicios relacionados con la
  copropiedad 17,05; electricidad 11,15.
- DANE, IPVN III trimestre 2026, boletín técnico, Gráfico 7 (annual change by area).
- Superintendencia Financiera, datos.gov.co w9zh-vetq (history to 25 Sep 2026) and qzsc-9esp
  (Oct-Nov 2026), CC BY-SA 4.0: "Adquisición de vivienda vis / no vis (colocación en pesos)",
  monthly average of tasa_efectiva_promedio weighted by montos_desembolsados.
"""
from posts_src.common import DANE, write_post
from twitternews.data_post import bar_slide, es_number, line_slide, number_slide

pct = lambda v: es_number(v, 1) + "%"

# --- Fri 11 Dec: housing costs in the November IPC ---
write_post("2026-12-11-ipc-vivienda", "2026-12-11", [
    bar_slide("Datos oficiales · IPC noviembre 2026",
              "La administración subió 17% en un año; el arriendo, 5,3%",
              ["Administración\n(copropiedad)", "Electricidad", "Inflación total", "Arriendo"],
              [17.05, 11.15, 6.62, 5.30], "Variación anual (%)", "Gasto",
              DANE + ". IPC, noviembre 2026. Diseño: Aldea AI.",
              note="Noviembre 2025 a noviembre 2026: algunos gastos de la vivienda frente a la inflación total.",
              highlight=["Administración\n(copropiedad)", "Arriendo"], fmt=pct),
], x_text="En un año, la administración de los conjuntos subió 17,05% y el arriendo 5,30%, frente a una inflación total de 6,62% (DANE, IPC noviembre 2026).",
   caption="En un año, la cuota de administración de los conjuntos (servicios relacionados con la copropiedad) subió 17,05%, la electricidad 11,15% y el arriendo 5,30%. La inflación total fue 6,62%. Noviembre 2025 a noviembre 2026.",
   source_line=DANE, campaign="ipc_nov_2026")

# --- Tue 15 Dec: new-housing prices (IPVN), carousel ---
areas = {"Cúcuta AM": 15.19, "Neiva": 14.03, "Ibagué": 13.14, "Pereira AM": 12.19, "Manizales": 11.98,
         "Bogotá y Soacha": 11.19, "Barranquilla AM": 10.26, "Popayán": 10.20, "Total 53 municipios": 9.97,
         "Medellín AM": 9.54, "Bucaramanga AM": 8.90, "Armenia": 8.56, "Cali": 8.26, "Cartagena": 7.14,
         "Pasto": 6.20, "Villavicencio": 5.18}
write_post("2026-12-15-ipvn", "2026-12-15", [
    number_slide("Datos oficiales · Vivienda nueva", "Precio de la vivienda nueva en Bogotá, en un año",
                 "+11,2%", "Subió el precio de la vivienda nueva en Bogotá y Soacha entre el tercer trimestre de 2025 y el de 2026. En el área metropolitana de Medellín subió 9,5%.",
                 DANE + ". Índice de Precios de la Vivienda Nueva (IPVN), III trimestre 2026."),
    bar_slide("Datos oficiales · Vivienda nueva", "Cuánto subió la vivienda nueva en cada ciudad",
              list(areas), list(areas.values()), "Variación anual del precio (%)", "Área urbana o metropolitana",
              DANE + ". IPVN, III trimestre 2026. Diseño: Aldea AI.",
              note="Tercer trimestre de 2025 a tercer trimestre de 2026.",
              highlight=["Bogotá y Soacha", "Medellín AM", "Total 53 municipios"], fmt=pct),
], x_text="La vivienda nueva subió 11,2% en Bogotá y Soacha y 9,5% en el área metropolitana de Medellín en un año (DANE, IPVN III trimestre 2026). El total de 53 municipios: 10,0%.",
   caption="El precio de la vivienda nueva subió 11,19% en Bogotá y Soacha y 9,54% en el área metropolitana de Medellín entre el tercer trimestre de 2025 y el de 2026. En los 53 municipios que mide el DANE, 9,97%. Desliza para ver todas las ciudades.",
   source_line=DANE, campaign="ipvn_2026_t3")

# --- Wed 16 Dec: mortgage rates, carousel ---
SFC = ("Fuente: Superintendencia Financiera de Colombia, datos.gov.co (CC BY-SA 4.0): créditos para compra de vivienda "
       "en pesos, tasa efectiva anual promedio ponderada por monto. Cálculos y diseño: Aldea AI.")
months = ["nov 2025", "dic", "ene 2026", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov 2026"]
novis = [12.54, 12.94, 13.00, 13.51, 13.88, 14.31, 14.74, 15.10, 15.21, 15.37, 15.46, 15.39, 15.33]
vis = [12.05, 12.42, 12.43, 12.88, 13.23, 13.48, 13.68, 14.14, 14.19, 14.31, 14.39, 14.27, 14.26]


def cuota(principal: float, ea: float, years: int = 20) -> float:
    """Fixed monthly payment in pesos for an effective annual rate `ea` (%)."""
    i = (1 + ea / 100) ** (1 / 12) - 1
    return principal * i / (1 - (1 + i) ** -(years * 12))


before, after = cuota(200e6, novis[0]), cuota(200e6, novis[-1])
diff_mil = round((after - before) / 1e3)
pesos = lambda v: '$' + es_number(round(v / 1e3) * 1e3, 0)
write_post("2026-12-16-tasas", "2026-12-16", [
    line_slide("Datos oficiales · Crédito de vivienda", "Las tasas hipotecarias no VIS subieron 2,8 puntos en un año",
               {"No VIS": (months, novis), "VIS": (months, vis)}, "Mes de desembolso", "Tasa efectiva anual (%)",
               SFC, fmt=lambda v: es_number(v, 1), percent=True),
    number_slide("Datos oficiales · Crédito de vivienda", "Cuánto más se paga cada mes por la subida de las tasas",
                 f"+${diff_mil} mil",
                 f"Cuota mensual de un crédito de $200 millones a 20 años: {pesos(before)} con la tasa no VIS de noviembre de 2025 ({pct(novis[0])}) y {pesos(after)} con la de noviembre de 2026 ({pct(novis[-1])}). Cuota fija en pesos, sin seguros.",
                 SFC),
], x_text=f"La tasa promedio de los créditos de vivienda no VIS pasó de {pct(novis[0])} a {pct(novis[-1])} en un año; la VIS, de {pct(vis[0])} a {pct(vis[-1])}. En un crédito de $200 millones a 20 años son ${diff_mil} mil más al mes.",
   caption=f"La tasa promedio de los créditos para comprar vivienda no VIS pasó de {pct(novis[0])} en noviembre de 2025 a {pct(novis[-1])} en noviembre de 2026; la de vivienda VIS, de {pct(vis[0])} a {pct(vis[-1])}. Para un crédito de $200 millones a 20 años, la cuota mensual subió ${diff_mil} mil: de {pesos(before)} a {pesos(after)}.",
   source_line="Fuente: Superintendencia Financiera de Colombia, datos.gov.co (CC BY-SA 4.0). Cálculos: Aldea AI.",
   campaign="tasas_nov_2026")
