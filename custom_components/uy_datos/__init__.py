"""Integración Datos Uruguay para Home Assistant."""
from __future__ import annotations

import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .api import UyDatosClient
from .const import DOMAIN, VERSION
from .coordinator import UyDatosCoordinator, update_interval_from

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.WEATHER, Platform.IMAGE]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configura la integración y crea el coordinador."""
    session = aiohttp.ClientSession()
    client = UyDatosClient(session)
    coordinator = UyDatosCoordinator(
        hass, entry, client, update_interval_from(entry)
    )
    await coordinator.async_config_entry_first_refresh()
    _LOGGER.debug("Datos Uruguay listo (%s módulos)", ", ".join(entry.data.get("modules", [])))

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "coordinator": coordinator,
        "client": client,
        "session": session,
        "version": VERSION,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_options))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Descarga la entrada y cierra la sesión HTTP."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        data = hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if data and data.get("session"):
            await data["session"].close()
    return unload_ok


async def _async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Recarga la entrada cuando cambian opciones."""
    await hass.config_entries.async_reload(entry.entry_id)