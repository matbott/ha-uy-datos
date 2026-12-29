"""Flujo de configuración de Datos Uruguay."""
from __future__ import annotations

import csv
import io
import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import UyDatosClient
from .const import (
    ALL_MODULES,
    CONF_INUMET_STATION,
    CONF_INUMET_ZONE,
    CONF_MODULES,
    CONF_PLAYA,
    CONF_PLUVIOMETRO,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    INUMET_BASE_URL,
    INUMET_ESTADO_ACTUAL,
    INUMET_PRONOSTICO,
    MODULE_INUMET,
    MODULE_PLAYAS,
    MODULE_PLUVIOMETROS,
    NAME,
    PLUVIOMETROS_URL,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)

MODULE_LABELS = {
    "inumet": "INUMET — clima, pronóstico y alertas",
    "playas": "Playas de Montevideo",
    "pluviometros": "Pluviómetros de Montevideo",
    "boya": "Boya meteorológica",
    "cotizaciones": "Cotizaciones (BROU)",
    "combustibles": "Precios de combustibles (ANCAP)",
    "supergas": "Precio del supergás (datosUruguay)",
    "peajes": "Precios de peajes (datosUruguay)",
    "tarifas_ute": "Tarifas eléctricas UTE (datosUruguay)",
    "novedades": "Novedades de datosUruguay",
}

FALLBACK_STATIONS = [{"name": "Prado", "id": 211}]
FALLBACK_ZONES = [{"name": "Área Metropolitana", "id": 88}]


class UyDatosConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Alta guiada con selección de módulos y fuente por módulo."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> "UyDatosOptionsFlow":
        return UyDatosOptionsFlow(config_entry)

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._data.update(user_input)
            modules = set(self._data.get(CONF_MODULES, []))
            if MODULE_INUMET in modules:
                return await self.async_step_inumet()
            if MODULE_PLAYAS in modules:
                return await self.async_step_playas()
            return await self.async_step_pluviometros()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_MODULES, default=[MODULE_INUMET]
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(value=m, label=MODULE_LABELS[m])
                                for m in ALL_MODULES
                            ],
                            multiple=True,
                        )
                    ),
                    vol.Required(
                        CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=5, max=120, step=5, unit_of_measurement="min"
                        )
                    ),
                }
            ),
            description_placeholders={"name": NAME, "version": VERSION},
        )

    async def async_step_inumet(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._data[CONF_INUMET_STATION] = user_input[CONF_INUMET_STATION]
            self._data[CONF_INUMET_ZONE] = user_input[CONF_INUMET_ZONE]
            if MODULE_PLAYAS in self._data.get(CONF_MODULES, []):
                return await self.async_step_playas()
            return await self.async_step_pluviometros()

        errors: dict[str, str] = {}
        stations, zones = FALLBACK_STATIONS, FALLBACK_ZONES
        try:
            stations, zones = await self._fetch_inumet_options()
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer INUMET: %s", err)
            errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="inumet",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_INUMET_STATION): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    value=str(item["id"]),
                                    label=f"{item['name']} ({item['id']})",
                                )
                                for item in stations
                            ]
                        )
                    ),
                    vol.Required(CONF_INUMET_ZONE): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    value=str(item["id"]), label=item["name"]
                                )
                                for item in zones
                            ]
                        )
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_playas(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._data[CONF_PLAYA] = user_input[CONF_PLAYA]
            return await self.async_step_pluviometros()

        errors: dict[str, str] = {}
        options: list[dict[str, str]] = []
        try:
            session = async_get_clientsession(self.hass)
            playas = await UyDatosClient(session).async_get_playas()
            options = [
                {"value": str(p["id"]), "label": str(p["name"])}
                for p in playas
                if p.get("id") and p.get("name")
            ]
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer playas: %s", err)
            errors["base"] = "cannot_connect"
        if not options:
            options = [{"value": "pocitos", "label": "Pocitos"}]
        return self.async_show_form(
            step_id="playas",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PLAYA): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=options)
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_pluviometros(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        modules = set(self._data.get(CONF_MODULES, []))
        if MODULE_PLUVIOMETROS not in modules:
            return self.async_create_entry(title=NAME, data=self._data)

        if user_input is not None:
            self._data[CONF_PLUVIOMETRO] = user_input[CONF_PLUVIOMETRO]
            return self.async_create_entry(title=NAME, data=self._data)

        errors: dict[str, str] = {}
        options: list[dict[str, str]] = []
        try:
            async with async_get_clientsession(self.hass).get(
                PLUVIOMETROS_URL, timeout=30
            ) as response:
                text = await response.text()
            seen: dict[str, str] = {}
            for row in csv.DictReader(io.StringIO(text)):
                key = row.get("estacion_id")
                if key and key not in seen:
                    seen[key] = row.get("estacion_descripcion", key)
            options = [{"value": k, "label": v} for k, v in seen.items()]
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer pluviómetros: %s", err)
            errors["base"] = "cannot_connect"
        if not options:
            options = [
                {
                    "value": "MVD:WeatherObserved:00006",
                    "label": "Estación Meteorológica - Centro",
                }
            ]
        return self.async_show_form(
            step_id="pluviometros",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_PLUVIOMETRO): selector.SelectSelector(
                        selector.SelectSelectorConfig(options=options)
                    )
                }
            ),
            errors=errors,
        )

    async def _fetch_inumet_options(self) -> tuple[list[dict], list[dict]]:
        session = async_get_clientsession(self.hass)
        async with session.get(
            f"{INUMET_BASE_URL}/{INUMET_ESTADO_ACTUAL}", timeout=20
        ) as response:
            estado = await response.json(content_type=None)
        async with session.get(
            f"{INUMET_BASE_URL}/{INUMET_PRONOSTICO}", timeout=20
        ) as response:
            pronostico = await response.json(content_type=None)
        stations = [
            {"name": s.get("estacion"), "id": s.get("id")}
            for s in estado.get("estaciones", [])
            if s.get("estacion") and s.get("id") is not None
        ]
        zones: dict[int, str] = {}
        for item in pronostico.get("items", []):
            if item.get("zonaId") is not None:
                zones[item["zonaId"]] = item.get("zonaLarga") or item.get("zonaCorta")
        zone_list = [{"name": v, "id": k} for k, v in sorted(zones.items())]
        return stations, zone_list


class UyDatosOptionsFlow(config_entries.OptionsFlow):
    """Edición de módulos, intervalo y fuentes (estación/zona/playa/pluviómetro)."""

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._data: dict[str, Any] = {}

    def _current_modules(self) -> list[str]:
        return list(
            self._entry.options.get(CONF_MODULES, self._entry.data.get(CONF_MODULES, []))
        )

    def _need_followup(self, modules: set[str]) -> bool:
        """Módulos recién habilitados a los que les falta elegir su fuente."""
        for module, key in (
            (MODULE_INUMET, CONF_INUMET_STATION),
            (MODULE_PLAYAS, CONF_PLAYA),
            (MODULE_PLUVIOMETROS, CONF_PLUVIOMETRO),
        ):
            if module not in modules:
                continue
            if self._data.get(key) not in (None, "") or self._current(key) not in (
                None,
                "",
            ):
                continue
            return True
        return False

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._data = dict(user_input)
            modules = set(self._data.get(CONF_MODULES, []))
            # Si se habilitaron módulos que aún no tienen fuente elegida,
            # pedirla ahora (evita sensores no disponibles hasta reabrir).
            if self._need_followup(modules):
                return await self._async_step_sources(modules)
            return self.async_create_entry(title="", data=self._data)

        current = self._current_modules()
        interval = self._entry.options.get(
            CONF_UPDATE_INTERVAL,
            self._entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        )
        schema: dict[Any, Any] = {
            vol.Required(CONF_MODULES, default=current): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=m, label=MODULE_LABELS[m])
                        for m in ALL_MODULES
                    ],
                    multiple=True,
                )
            ),
            vol.Required(
                CONF_UPDATE_INTERVAL, default=interval
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=5, max=120, step=5, unit_of_measurement="min"
                )
            ),
        }
        # Fuentes de los módulos ya configurados (se pueden cambiar acá mismo).
        modules = set(current)
        errors: dict[str, str] = {}
        if MODULE_INUMET in modules and self._current(CONF_INUMET_STATION) not in (None, ""):
            schema.update(await self._source_fields_inumet(errors))
        if MODULE_PLAYAS in modules and self._current(CONF_PLAYA) not in (None, ""):
            schema[vol.Required(CONF_PLAYA, default=self._current(CONF_PLAYA))] = (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(options=await self._playa_options())
                )
            )
        if MODULE_PLUVIOMETROS in modules and self._current(CONF_PLUVIOMETRO) not in (None, ""):
            schema[
                vol.Required(CONF_PLUVIOMETRO, default=self._current(CONF_PLUVIOMETRO))
            ] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=await self._pluviometro_options())
            )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(schema),
            errors=errors,
        )

    async def async_step_sources(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Paso de seguimiento: fuentes de los módulos recién habilitados."""
        modules = set(self._data.get(CONF_MODULES, []))
        if user_input is not None:
            self._data.update(user_input)
            return self.async_create_entry(title="", data=self._data)
        return await self._async_step_sources(modules)

    async def _source_fields_inumet(self, errors: dict[str, str]) -> dict[Any, Any]:
        stations, zones = FALLBACK_STATIONS, FALLBACK_ZONES
        try:
            stations, zones = await self._fetch_inumet_options()
        except Exception:  # noqa: BLE001
            errors["base"] = "cannot_connect"
        default_station = self._current(CONF_INUMET_STATION)
        default_zone = self._current(CONF_INUMET_ZONE)
        station_req = vol.Required(CONF_INUMET_STATION)
        if default_station not in (None, ""):
            station_req = vol.Required(CONF_INUMET_STATION, default=str(default_station))
        zone_req = vol.Required(CONF_INUMET_ZONE)
        if default_zone not in (None, ""):
            zone_req = vol.Required(CONF_INUMET_ZONE, default=str(default_zone))
        return {
            station_req: selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(
                            value=str(item["id"]),
                            label=f"{item['name']} ({item['id']})",
                        )
                        for item in stations
                    ]
                )
            ),
            zone_req: selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        selector.SelectOptionDict(value=str(item["id"]), label=item["name"])
                        for item in zones
                    ]
                )
            ),
        }

    async def _async_step_sources(
        self, modules: set[str]
    ) -> config_entries.ConfigFlowResult:
        schema: dict[Any, Any] = {}
        errors: dict[str, str] = {}

        if (
            MODULE_INUMET in modules
            and self._data.get(CONF_INUMET_STATION) in (None, "")
            and self._current(CONF_INUMET_STATION) in (None, "")
        ):
            schema.update(await self._source_fields_inumet(errors))

        if (
            MODULE_PLAYAS in modules
            and self._data.get(CONF_PLAYA) in (None, "")
            and self._current(CONF_PLAYA) in (None, "")
        ):
            schema[vol.Required(CONF_PLAYA)] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=await self._playa_options())
            )

        if (
            MODULE_PLUVIOMETROS in modules
            and self._data.get(CONF_PLUVIOMETRO) in (None, "")
            and self._current(CONF_PLUVIOMETRO) in (None, "")
        ):
            schema[vol.Required(CONF_PLUVIOMETRO)] = selector.SelectSelector(
                selector.SelectSelectorConfig(options=await self._pluviometro_options())
            )

        if not schema:
            return self.async_create_entry(title="", data=self._data)

        return self.async_show_form(
            step_id="sources",
            data_schema=vol.Schema(schema),
            errors=errors,
        )

    def _current(self, key: str):
        """Valor actual: options primero, data después; None si no está."""
        return self._entry.options.get(key, self._entry.data.get(key))

    async def _playa_options(self) -> list[dict[str, str]]:
        try:
            session = async_get_clientsession(self.hass)
            playas = await UyDatosClient(session).async_get_playas()
            options = [
                {"value": str(p["id"]), "label": str(p["name"])}
                for p in playas
                if p.get("id") and p.get("name")
            ]
            if options:
                return options
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer playas: %s", err)
        return [{"value": "pocitos", "label": "Pocitos"}]

    async def _pluviometro_options(self) -> list[dict[str, str]]:
        try:
            async with async_get_clientsession(self.hass).get(
                PLUVIOMETROS_URL, timeout=30
            ) as response:
                text = await response.text()
            seen: dict[str, str] = {}
            for row in csv.DictReader(io.StringIO(text)):
                key = row.get("estacion_id")
                if key and key not in seen:
                    seen[key] = row.get("estacion_descripcion", key)
            options = [{"value": k, "label": v} for k, v in seen.items()]
            if options:
                return options
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer pluviómetros: %s", err)
        return [
            {
                "value": "MVD:WeatherObserved:00006",
                "label": "Estación Meteorológica - Centro",
            }
        ]

    async def _fetch_inumet_options(self) -> tuple[list[dict], list[dict]]:
        session = async_get_clientsession(self.hass)
        async with session.get(
            f"{INUMET_BASE_URL}/{INUMET_ESTADO_ACTUAL}", timeout=20
        ) as response:
            estado = await response.json(content_type=None)
        async with session.get(
            f"{INUMET_BASE_URL}/{INUMET_PRONOSTICO}", timeout=20
        ) as response:
            pronostico = await response.json(content_type=None)
        stations = [
            {"name": s.get("estacion"), "id": s.get("id")}
            for s in estado.get("estaciones", [])
            if s.get("estacion") and s.get("id") is not None
        ]
        zones: dict[int, str] = {}
        for item in pronostico.get("items", []):
            if item.get("zonaId") is not None:
                zones[item["zonaId"]] = item.get("zonaLarga") or item.get("zonaCorta")
        zone_list = [{"name": v, "id": k} for k, v in sorted(zones.items())]
        return stations, zone_list