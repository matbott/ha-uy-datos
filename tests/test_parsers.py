"""Prueba offline de los parsers de Datos Uruguay contra respuestas reales."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from custom_components.uy_datos import parsers

scratch = Path("/root/.hermes/cache/scratch")
brou = (scratch / "brou.html").read_text(encoding="utf-8", errors="replace")
cot = parsers.parse_brou_cotizaciones(brou)
assert "Dólar" in cot, cot.keys()
assert cot["Dólar"]["compra"] == 40.0 and cot["Dólar"]["venta"] == 42.6, cot["Dólar"]
print("BROU:", cot["Dólar"], cot.get("Euro"), cot.get("Unidad Indexada"))

ancap = (scratch / "ancap_hist.html").read_text(encoding="utf-8", errors="replace")
comb = parsers.parse_ancap_combustibles(ancap)
print("ANCAP vigente:", comb["vigente"])
assert comb["vigente"]["fecha"] == "01/12/2026", comb["vigente"]
assert comb["vigente"]["Super 95-30S"] == 87.01
assert comb["vigente"]["Premium 97 30S"] == 89.49

estado = json.loads((scratch / "reportes_estadoActual_estadoActualV2.mch").read_text())
prado = next(e for e in estado["estaciones"] if e["estacion"] == "Prado")
print("INUMET Prado:", prado["temperatura"], prado["humedad"], prado["intViento"], prado["textotiempoPresente"])

serie = json.loads((scratch / "reportes_estadoActual_datos_inumet_ui_publica.mch").read_text())
idx = next(i for i, s in enumerate(serie["estaciones"]) if s["nombre"] == "Prado")
vars_ = [v["idStr"] for v in serie["variables"]]
for name, obs in zip(vars_, serie["observaciones"]):
    print("  serie", name, obs["datos"][idx][-2:])

alertas = json.loads((scratch / "reportes_riesgo_advGral.mch").read_text())
print("Alertas:", len(alertas["advertencias"]), [a["fenomeno"] for a in alertas["advertencias"]])

casillas = json.loads((scratch / "pci_api_casillas.json").read_text())
props = casillas["features"][0]["properties"]
print("Playa:", props["beachName"], "health", props["healthFlag"], props["healthFlagCauseDesc"], "safety", props["safetyFlag"])
assert props["healthFlag"] in ("true", "false")

import csv, io
rows = list(csv.DictReader(open(scratch / "pluvio.csv", encoding="utf-8")))
print("Pluviometros filas:", len(rows), "estaciones:", len({r["estacion_id"] for r in rows}))
print("OK")