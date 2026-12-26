"""Sensores binarios de Datos Uruguay (alertas INUMET)."""
from __future__ import annotations

import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import parse_inumet_datetime
from .const import (
    CONF_MODULES,
    DOMAIN,
    MANUFACTURER,
    MODULE_INUMET,
    NAME,
    VERSION,
)
from .coordinator import UyDatosCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    modules = set(entry.options.get(CONF_MODULES, entry.data.get(CONF_MODULES, [])))
    coordinator: UyDatosCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    if MODULE_INUMET in modules:
        async_add_entities([UyDatosAlertasBinary(coordinator, entry)])


class UyDatosAlertasBinary(CoordinatorEntity[UyDatosCoordinator], BinarySensorEntity):
    """True si hay una advertencia meteorológica vigente que alcanza la zona."""

    _attr_has_entity_name = True
    _attr_name = "Alerta meteorológica"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: UyDatosCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_alerta"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{MODULE_INUMET}")},
            name=f"{NAME} — Inumet",
            manufacturer=MANUFACTURER,
            sw_version=VERSION,
            model=MODULE_INUMET,
        )

    def _alertas(self) -> list[dict]:
        inumet = (self.coordinator.data or {}).get("inumet") or {}
        alertas = inumet.get("alertas") or {}
        items = list(alertas.get("advertencias") or [])
        avisos = inumet.get("avisos") or {}
        items += list(avisos.get("advertencias") or [])
        return [a for a in items if isinstance(a, dict)]

    @property
    def is_on(self) -> bool:
        return bool(self._alertas())

    @property
    def extra_state_attributes(self):
        items = self._alertas()
        if not items:
            return None
        resumen = []
        for item in items:
            resumen.append(
                {
                    "fenomeno": item.get("fenomeno"),
                    "probabilidad": item.get("probabilidad"),
                    "comienzo": item.get("comienzo"),
                    "finalizacion": item.get("finalizacion"),
                    "zonas": [
                        z.get("label") for z in (item.get("zonasArray") or []) if z.get("label")
                    ],
                    "nivel": item.get("riesgoFenomeno"),
                }
            )
        return {"cantidad": len(resumen), "alertas": resumen}
