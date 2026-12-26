"""Geometría para saber si el hogar cae dentro del área de una advertencia INUMET."""
from __future__ import annotations

Point = tuple[float, float]


def point_in_polygon(lat: float, lon: float, polygon: list[dict]) -> bool:
    """Ray casting sobre un polígono INUMET ([{"lat":..,"lng":..}, ...])."""
    pts: list[Point] = []
    for p in polygon or []:
        try:
            pts.append((float(p["lat"]), float(p["lng"])))
        except (KeyError, TypeError, ValueError):
            continue
    if len(pts) < 3:
        return False
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        yi, xi = pts[i]
        yj, xj = pts[j]
        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_alert(lat: float, lon: float, alert: dict) -> bool:
    """True si el punto está en cualquiera de los polígonos de la advertencia."""
    for polygon in alert.get("coordsPoligonos") or []:
        if isinstance(polygon, dict):
            # algunas fuentes lo traen como {coords: [...]}
            polygon = polygon.get("coords") or polygon.get("points") or []
        if point_in_polygon(lat, lon, polygon):
            return True
    return False


def departments_from_alert(alert: dict) -> list[str]:
    """Departamentos afectados según zonasArray (fallback al texto de zonas)."""
    out = []
    for zona in alert.get("zonasArray") or []:
        label = zona.get("label") or zona.get("id")
        if label and label not in out:
            out.append(str(label))
    if not out:
        # "Artigas : Baltasar Brum, ... .Cerro Largo : ..."
        texto = alert.get("zonas") or ""
        if isinstance(texto, str):
            for part in texto.split("."):
                if ":" in part:
                    name = part.split(":", 1)[0].strip()
                    if name and name not in out:
                        out.append(name)
    return out


def affected_alerts(lat: float, lon: float, alerts: list[dict]) -> list[dict]:
    """Devuelve las advertencias cuyo polígono contiene el punto del hogar."""
    return [a for a in alerts if isinstance(a, dict) and point_in_alert(lat, lon, a)]
