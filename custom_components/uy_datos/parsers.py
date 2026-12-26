"""Parsers puros (sin Home Assistant ni aiohttp) de las fuentes HTML de Uruguay.

Se mantienen acá para poder probarlos sin instalar Home Assistant.
"""
from __future__ import annotations

import html as html_lib
import re
from typing import Any


def _strip_tags(fragment: str) -> str:
    cleaned = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).replace("&nbsp;", " ")
    return html_lib.unescape(cleaned).strip()


def _num(value: Any) -> float | None:
    """Convierte números en formato uruguayo (coma decimal, punto de miles)."""
    if value is None:
        return None
    s = str(value).strip().replace(" ", "").replace("&nbsp;", "")
    if not s or s in {"-", "S/C", "S/C.", "S/c"}:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def parse_brou_cotizaciones(html: str) -> dict[str, dict[str, float | None]]:
    """Extrae compra/venta por moneda de la tabla de cotizaciones del BROU."""
    result: dict[str, dict[str, float | None]] = {}
    table = re.search(r"<table.*?</table>", html, re.S | re.I)
    if not table:
        return result
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table.group(0), re.S | re.I):
        cells = [
            _strip_tags(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
        ]
        cells = [c for c in cells if c]
        if len(cells) < 3:
            continue
        nums = [_num(c) for c in cells[1:]]
        result[cells[0]] = {
            "compra": nums[0] if len(nums) > 0 else None,
            "venta": nums[1] if len(nums) > 1 else None,
        }
    return result


def parse_ancap_combustibles(html: str) -> dict[str, Any]:
    """Extrae precios vigentes de la tabla histórica de ANCAP."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S | re.I)
    header: list[str] | None = None
    data: list[dict[str, Any]] = []
    for row in rows:
        cells = [
            _strip_tags(c)
            for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S | re.I)
        ]
        cells = [c for c in cells if c]
        if not cells:
            continue
        if header is None and any("Super" in c for c in cells):
            header = cells
            continue
        if header and re.match(r"\d{2}/\d{2}/\d{4}", cells[0]):
            entry: dict[str, Any] = {"fecha": cells[0]}
            for key, value in zip(header[1:], cells[1:]):
                entry[key] = _num(value)
            data.append(entry)
    if not data:
        return {"vigente": None, "anterior": None, "historial": []}
    return {
        "vigente": data[0],
        "anterior": data[1] if len(data) > 1 else None,
        "historial": data[:12],
    }
