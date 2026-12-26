"""Clientes HTTP de las fuentes públicas de Datos Uruguay."""
from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import re
from datetime import datetime
from time import monotonic
from typing import Any

import aiohttp

from .parsers import parse_ancap_combustibles, parse_brou_cotizaciones
from .const import (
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


class UyDatosError(Exception):
    """Error al leer una fuente de datos uruguaya."""


def decode_json(text: str, source: str = "datos") -> Any:
    try:
        return json.loads(text)
    except (TypeError, json.JSONDecodeError) as err:
        raise UyDatosError(f"Respuesta JSON inválida de {source}") from err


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

    # -- Cotizaciones (BROU) ----------------------------------------
    async def async_get_cotizaciones(self) -> dict[str, dict[str, float | None]]:
        html = await self._get_text(BROU_URL, timeout=25)
        return parse_brou_cotizaciones(html)

    # -- Combustibles (ANCAP) ---------------------------------------
    async def async_get_combustibles(self) -> dict[str, Any]:
        html = await self._get_text(ANCAP_URL, timeout=25)
        return parse_ancap_combustibles(html)