"""Coordinador único: consulta solo los módulos habilitados."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import UyDatosClient, UyDatosError
from .const import (
    CONF_MODULES,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MODULE_BOYA,
    MODULE_COMBUSTIBLES,
    MODULE_COTIZACIONES,
    MODULE_INUMET,
    MODULE_NOVEDADES,
    MODULE_PEAJES,
    MODULE_PLAYAS,
    MODULE_PLUVIOMETROS,
    MODULE_SUPERGAS,
    MODULE_TARIFAS_UTE,
)

_LOGGER = logging.getLogger(__name__)

BOYA_VARIABLES = ("oleaje", "presion", "precipitacion", "corriente")


class UyDatosCoordinator(DataUpdateCoordinator):
    """Un coordinador que consulta solo los módulos habilitados."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: UyDatosClient,
        update_interval: timedelta,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=update_interval,
            config_entry=entry,
        )
        self.client = client
        self.entry = entry
        self.module_errors: dict[str, str] = {}

    def _modules(self) -> list[str]:
        return list(
            self.entry.options.get(
                CONF_MODULES, self.entry.data.get(CONF_MODULES, [])
            )
        )

    async def _async_update_data(self) -> dict:
        modules = self._modules()
        data: dict = {"modules": list(modules)}
        errors: dict[str, str] = {}
        attempted = 0

        if MODULE_INUMET in modules:
            attempted += 1
            try:
                data["inumet"] = await self._fetch_inumet()
            except UyDatosError as err:
                errors[MODULE_INUMET] = str(err)

        if MODULE_PLAYAS in modules:
            attempted += 1
            try:
                data["playas"] = await self.client.async_get_casillas()
            except UyDatosError as err:
                errors[MODULE_PLAYAS] = str(err)

        if MODULE_PLUVIOMETROS in modules:
            attempted += 1
            try:
                data["pluviometros"] = await self.client.async_get_pluviometros()
            except UyDatosError as err:
                errors[MODULE_PLUVIOMETROS] = str(err)

        if MODULE_BOYA in modules:
            attempted += 1
            boya: dict[str, list] = {}
            boya_errors = 0
            for variable in BOYA_VARIABLES:
                try:
                    boya[variable] = await self.client.async_get_boya(variable)
                except UyDatosError as err:
                    boya_errors += 1
                    errors[f"boya_{variable}"] = str(err)
            data["boya"] = boya
            if boya_errors == len(BOYA_VARIABLES):
                errors[MODULE_BOYA] = "; ".join(
                    v for k, v in errors.items() if k.startswith("boya_")
                )

        if MODULE_COTIZACIONES in modules:
            attempted += 1
            try:
                data["cotizaciones"] = await self.client.async_get_cotizaciones()
            except UyDatosError as err:
                errors[MODULE_COTIZACIONES] = str(err)

        if MODULE_COMBUSTIBLES in modules:
            attempted += 1
            try:
                data["combustibles"] = await self.client.async_get_combustibles()
            except UyDatosError as err:
                errors[MODULE_COMBUSTIBLES] = str(err)

        if MODULE_SUPERGAS in modules:
            attempted += 1
            try:
                data["supergas"] = await self.client.async_get_supergas()
            except UyDatosError as err:
                errors[MODULE_SUPERGAS] = str(err)

        if MODULE_PEAJES in modules:
            attempted += 1
            try:
                data["peajes"] = await self.client.async_get_peajes()
            except UyDatosError as err:
                errors[MODULE_PEAJES] = str(err)

        if MODULE_TARIFAS_UTE in modules:
            attempted += 1
            try:
                data["tarifas_ute"] = await self.client.async_get_tarifas_ute()
            except UyDatosError as err:
                errors[MODULE_TARIFAS_UTE] = str(err)

        if MODULE_NOVEDADES in modules:
            attempted += 1
            try:
                data["novedades"] = await self.client.async_get_novedades()
            except UyDatosError as err:
                errors[MODULE_NOVEDADES] = str(err)

        self.module_errors = errors
        fetched = [
            k
            for k in (
                "inumet",
                "playas",
                "pluviometros",
                "boya",
                "cotizaciones",
                "combustibles",
                "supergas",
                "peajes",
                "tarifas_ute",
                "novedades",
            )
            if k in data
        ]
        if attempted and not fetched:
            raise UpdateFailed("; ".join(f"{k}: {v}" for k, v in errors.items()))
        return data

    async def _fetch_inumet(self) -> dict:
        estado, pronostico, alertas, avisos = await asyncio.gather(
            self.client.async_get_estado_actual(),
            self.client.async_get_pronostico(),
            self.client.async_get_alertas(),
            self.client.async_get_avisos(),
        )
        try:
            serie = await self.client.async_get_serie_horaria()
        except UyDatosError:
            serie = {}
        try:
            uv_url = await self.client.async_get_uv_url()
        except UyDatosError:
            uv_url = None
        try:
            fwi = await self.client.async_get_fwi_urls()
        except UyDatosError:
            fwi = []
        return {
            "estado_actual": estado,
            "pronostico": pronostico,
            "adv_gral": alertas,
            "avisos": avisos,
            "serie": serie,
            "latest_uv_url": uv_url,
            "fwi_candidates": fwi,
        }


def update_interval_from(entry: ConfigEntry) -> timedelta:
    interval = entry.options.get(
        CONF_UPDATE_INTERVAL,
        entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
    )
    try:
        return timedelta(minutes=max(5, int(interval)))
    except (TypeError, ValueError):
        return timedelta(minutes=DEFAULT_UPDATE_INTERVAL)