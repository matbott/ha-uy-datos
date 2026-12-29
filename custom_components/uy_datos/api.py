"""Clientes HTTP de las fuentes públicas de Datos Uruguay."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from datetime import datetime
from time import monotonic
from typing import Any

import aiohttp

from .parsers import parse_ancap_combustibles, parse_brou_cotizaciones
from .const import (
    DATOSUY_BASE_URL,
    DATOSUY_ELECTRICITY,
    DATOSUY_LPG,
    DATOSUY_TOLL,
    DATOSUY_UPDATES,
    ANCAP_URL,
    BOYA_URLS,
    BROU_URL,
    INUMET_ALERTAS,
    INUMET_AVISOS,
    INUMET_BASE_URL,
    INUMET_ESTADO_ACTUAL,
    INUMET_ESTACIONES,
    INUMET_INFO_RESOURCES,
    INUMET_PRONOSTICO,
    INUMET_SERIE_HORARIA,
    PCI_BASE_URL,
    PCI_CASILLAS,
    PCI_CLIMA,
    PCI_PLAYAS,
    PLUVIOMETROS_URL,
)

_LOGGER = logging.getLogger(__name__)

RESOURCE_CACHE_SECONDS = 6 * 60 * 60


def dt_util_now_local() -> datetime:
    """Hora local UTC-3 de Uruguay (sin depender de Home Assistant)."""
    return datetime.now(timezone(timedelta(hours=-3)))


class UyDatosError(Exception):
    """Error al leer una fuente de datos uruguaya."""


def decode_json(text: str, source: str = "datos") -> Any:
    try:
        return json.loads(text)
    except (TypeError, json.JSONDecodeError) as err:
        raise UyDatosError(f"Respuesta JSON inválida de {source}") from err




def _latest_series(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Del formato datosUruguay {data:[{date,series,value}]} devuelve la fila más
    reciente por serie: {"supergas": {"date": ..., "value": ..., "previous": ...}}.
    Los datos vienen del más nuevo al más antiguo.
    """
    out: dict[str, dict[str, Any]] = {}
    for row in payload.get("data") or []:
        if not isinstance(row, dict):
            continue
        series = str(row.get("series") or "default")
        entry = out.setdefault(series, {"date": None, "value": None, "previous": None, "previous_date": None})
        if entry["date"] is None:
            entry["date"] = row.get("date")
            entry["value"] = row.get("value")
        elif entry["previous"] is None:
            entry["previous"] = row.get("value")
            entry["previous_date"] = row.get("date")
    return out

class UyDatosClient:
    """Lee las fuentes públicas sin dependencias externas más allá de aiohttp."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._resources = {
            "estaciones": INUMET_ESTACIONES,
            "estadoactual": INUMET_ESTADO_ACTUAL,
            "pronosticoV2": INUMET_PRONOSTICO,
            "nivelRiesgoV2": INUMET_ALERTAS,
        }
        self._resources_updated = 0.0
        self._resources_lock = asyncio.Lock()

    # -- helpers -----------------------------------------------------
    async def _get_text(self, url: str, timeout: int = 20) -> str:
        try:
            async with self._session.get(
                url, timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                if response.status != 200:
                    raise UyDatosError(f"HTTP {response.status} en {url}")
                return await response.text()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise UyDatosError(f"No se pudo consultar {url}: {err}") from err

    async def _get_json(self, url: str) -> Any:
        return decode_json(await self._get_text(url), url)

    @staticmethod
    def _inumet(path: str) -> str:
        return f"{INUMET_BASE_URL}/{path.lstrip('/')}"

    async def async_get_resources(self) -> dict[str, str]:
        """Descubre las rutas vigentes de INUMET desde su índice móvil."""
        if monotonic() - self._resources_updated < RESOURCE_CACHE_SECONDS:
            return self._resources
        async with self._resources_lock:
            if monotonic() - self._resources_updated < RESOURCE_CACHE_SECONDS:
                return self._resources
            try:
                data = await self._get_json(self._inumet(INUMET_INFO_RESOURCES))
                for item in data.get("info_recursos", []):
                    if not isinstance(item, dict):
                        continue
                    name, url = item.get("nombre"), item.get("url")
                    if (
                        isinstance(name, str)
                        and isinstance(url, str)
                        and "://" not in url
                        and not url.startswith("//")
                    ):
                        self._resources[name] = url
            except UyDatosError as err:
                _LOGGER.debug("No se pudo actualizar el índice de recursos: %s", err)
            self._resources_updated = monotonic()
            return self._resources

    # -- INUMET ------------------------------------------------------
    async def async_get_estado_actual(self) -> dict[str, Any]:
        return await self._get_json(self._inumet(INUMET_ESTADO_ACTUAL))

    async def async_get_serie_horaria(self) -> dict[str, Any]:
        return await self._get_json(self._inumet(INUMET_SERIE_HORARIA))

    async def async_get_pronostico(self) -> dict[str, Any]:
        return await self._get_json(self._inumet(INUMET_PRONOSTICO))

    async def async_get_alertas(self) -> dict[str, Any]:
        resources = await self.async_get_resources()
        path = resources.get("nivelRiesgoV2", INUMET_ALERTAS)
        try:
            return await self._get_json(self._inumet(path))
        except UyDatosError:
            return await self._get_json(self._inumet(INUMET_ALERTAS))

    async def async_get_avisos(self) -> dict[str, Any]:
        return await self._get_json(self._inumet(INUMET_AVISOS))

    async def async_get_estaciones(self) -> dict[str, Any]:
        return await self._get_json(self._inumet(INUMET_ESTACIONES))

    # -- Montevideo playas (PCI) ------------------------------------
    async def async_get_playas(self) -> list[dict[str, Any]]:
        data = await self._get_json(f"{PCI_BASE_URL}/{PCI_PLAYAS}")
        return data if isinstance(data, list) else []

    async def async_get_casillas(self) -> dict[str, Any]:
        return await self._get_json(f"{PCI_BASE_URL}/{PCI_CASILLAS}")

    async def async_get_clima_pci(self) -> dict[str, Any]:
        return await self._get_json(f"{PCI_BASE_URL}/{PCI_CLIMA}")

    # -- Montevideo datos abiertos ----------------------------------
    async def async_get_pluviometros(self) -> list[dict[str, str]]:
        text = await self._get_text(PLUVIOMETROS_URL, timeout=30)
        return list(csv.DictReader(io.StringIO(text)))

    async def async_get_boya(self, variable: str) -> list[dict[str, str]]:
        url = BOYA_URLS.get(variable)
        if not url:
            raise UyDatosError(f"Variable de boya desconocida: {variable}")
        text = await self._get_text(url, timeout=20)
        if not text.strip():
            return []  # la fuente existe pero hoy no publica datos
        return list(csv.DictReader(io.StringIO(text)))


    # -- Mapas de INUMET (UV, FWI) ----------------------------------
    async def async_get_uv_url(self) -> str | None:
        """Última imagen del índice UV desde el listado del visualizador."""
        data = await self._get_json(self._inumet("reportes/geonetcast/uv.json"))
        base = f"{INUMET_BASE_URL}/reportes/geonetcast"
        paths = [
            p
            for p in data.get("LES-inidice_uv", [])
            if isinstance(p, str) and p.rsplit("/", 1)[-1].startswith("iuvmax_")
        ] or [
            p
            for p in data.get("LES-inidice_uv", [])
            if isinstance(p, str) and p.rsplit("/", 1)[-1].startswith("iuv_")
        ]
        if not paths:
            return None
        return f"{base}/{max(paths)}"

    async def async_get_fwi_urls(self, days: int = 3) -> list[tuple[str, str | None]]:
        """URLs candidatas de FWI_YYYY_MM_DD.png desde el día de hoy hacia atrás."""
        today = dt_util_now_local()
        out: list[tuple[str, str | None]] = []
        for offset in range(days):
            day = today - timedelta(days=offset)
            name = day.strftime("FWI_%Y_%m_%d.png")
            url = self._inumet(f"reportes/fwi/{name}")
            exists = await self._url_exists(url)
            out.append((day.strftime("%Y-%m-%d"), url if exists else None))
        return out


    # -- datosUruguay (JSON, CC BY 4.0) -----------------------------
    async def _datosuy(self, indicator: str, limit: int = 20) -> dict[str, Any]:
        data = await self._get_json(f"{DATOSUY_BASE_URL}/{indicator}?limit={limit}")
        if not isinstance(data, dict) or "data" not in data:
            raise UyDatosError(f"Respuesta inesperada de datosUruguay/{indicator}")
        return data

    async def async_get_supergas(self) -> dict[str, Any]:
        """Último precio del supergás (UYU/kg) — ANCAP vía datosUruguay."""
        raw = await self._datosuy(DATOSUY_LPG, limit=5)
        latest = _latest_series(raw)
        return {"latest": latest, "meta": raw.get("meta") or {}}

    async def async_get_peajes(self) -> dict[str, Any]:
        """Precios de peajes vigentes (básica, SUCIVE, telepeaje) — MTOP."""
        raw = await self._datosuy(DATOSUY_TOLL, limit=12)
        latest = _latest_series(raw)
        # el original completo (3 series × últimos períodos) para comparar
        return {"latest": latest, "meta": raw.get("meta") or {}}

    async def async_get_tarifas_ute(self) -> dict[str, Any]:
        """Tarifas eléctricas residenciales UTE (UYU/kWh) por serie."""
        raw = await self._datosuy(DATOSUY_ELECTRICITY, limit=40)
        return {"latest": _latest_series(raw), "meta": raw.get("meta") or {}}

    async def async_get_novedades(self) -> dict[str, Any]:
        """Últimas novedades (títulos + resumen + link) de datosUruguay."""
        raw = await self._datosuy(DATOSUY_UPDATES, limit=10)
        rows = [r for r in (raw.get("data") or []) if isinstance(r, dict)]
        return {"items": rows, "latest": rows[0] if rows else None, "meta": raw.get("meta") or {}}

    async def _url_exists(self, url: str, timeout: int = 15) -> bool:
        try:
            async with self._session.head(
                url, timeout=aiohttp.ClientTimeout(total=timeout), allow_redirects=True
            ) as response:
                return response.status == 200
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return False

    # -- Cotizaciones (BROU) ----------------------------------------
    async def async_get_cotizaciones(self) -> dict[str, dict[str, float | None]]:
        html = await self._get_text(BROU_URL, timeout=25)
        return parse_brou_cotizaciones(html)

    # -- Combustibles (ANCAP) ---------------------------------------
    async def async_get_combustibles(self) -> dict[str, Any]:
        html = await self._get_text(ANCAP_URL, timeout=25)
        return parse_ancap_combustibles(html)