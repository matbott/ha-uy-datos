"""Prueba offline de geo.py y de image.py (sin Home Assistant)."""
import importlib.util, json, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "custom_components" / "uy_datos"
spec = importlib.util.spec_from_file_location("geo", BASE / "geo.py")
geo = importlib.util.module_from_spec(spec); spec.loader.exec_module(geo)

adv = json.load(open("/root/.hermes/cache/scratch/reportes_riesgo_advGral.mch"))
w = adv["advertencias"][0]
assert geo.departments_from_alert(w)[:2] == ["Artigas", "Cerro Largo"], geo.departments_from_alert(w)[:2]
assert not geo.point_in_alert(-34.80, -55.91, w)          # Montevideo, fuera del polígono
assert geo.point_in_alert(-30.4, -56.5, w)               # dentro del polígono (Artigas)
assert len(geo.affected_alerts(-34.80, -55.91, [w])) == 0
assert len(geo.affected_alerts(-30.4, -56.5, [w])) == 1
print("geo OK:", geo.departments_from_alert(w))
