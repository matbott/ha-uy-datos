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

from .const import (
    CONF_MODULES,
    DOMAIN,
    MANUFACTURER,
    MODULE_INUMET,
    NAME,
    VERSION,
)
from .coordinator import UyDatosCoordinator
from .geo import affected_alerts, departments_from_alert

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    modules = set(entry.options.get(CONF_MODULES, entry.data.get(CONF_MODULES, [])))
    coordinator: UyDatosCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    if MODULE_INUMET in modules:
        async_add_entities(
            [UyDatosAlertasBinary(coordinator, entry), UyDatosAfectadoBinary(coordinator, entry)]
        )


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
        items: list[dict] = []
        for key in ("adv_gral", "avisos", "alertas"):
            feed = inumet.get(key) or {}
            items += [a for a in (feed.get("advertencias") or []) if isinstance(a, dict)]
        return items

    def _hogar(self) -> tuple[float, float] | None:
        """Coordenadas del hogar: atributos de la entrada si están, si no las de HA."""
        lat = self.coordinator.hass.config.latitude
        lon = self.coordinator.hass.config.longitude
        if lat is None or lon is None:
            return None
        return float(lat), float(lon)

    def _afectado(self) -> list[dict]:
        coords = self._hogar()
        if not coords:
            return []
        return affected_alerts(coords[0], coords[1], self._alertas())

    @property
    def is_on(self) -> bool:
        return bool(self._alertas())

    @property
    def extra_state_attributes(self):
        items = self._alertas()
        resumen = []
        for item in items:
            resumen.append(
                {
                    "fenomeno": item.get("fenomeno"),
                    "probabilidad": item.get("probabilidad"),
                    "comienzo": item.get("comienzo"),
                    "finalizacion": item.get("finalizacion"),
                    "zonas": departments_from_alert(item),
                    "nivel": item.get("riesgoFenomeno"),
                }
            )
        afectadas = self._afectado()
        nombres = sorted({str(a.get("fenomeno")) for a in afectadas if a.get("fenomeno")})
        return {
            "cantidad": len(resumen),
            "alertas": resumen,
            # "el hogar está dentro del polígono de alguna advertencia"
            "afectado": bool(afectadas),
            "fenomenos_afectados": nombres,
            "cantidad_afectadas": len(afectadas),
            "coordenadas_hogar": list(self._hogar() or []),
        }

class UyDatosAfectadoBinary(CoordinatorEntity[UyDatosCoordinator], BinarySensorEntity):
    """True solo si el hogar está dentro del polígono de una advertencia."""

    _attr_has_entity_name = True
    _attr_name = "Alerta me afecta"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: UyDatosCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_alerta_afecta"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{MODULE_INUMET}")},
            name=f"{NAME} — Inumet",
            manufacturer=MANUFACTURER,
            sw_version=VERSION,
            model=MODULE_INUMET,
        )

    def _alertas(self) -> list[dict]:
        inumet = (self.coordinator.data or {}).get("inumet") or {}
        items: list[dict] = []
        for key in ("adv_gral", "avisos", "alertas"):
            items += [
                a for a in ((inumet.get(key) or {}).get("advertencias") or [])
                if isinstance(a, dict)
            ]
        return items

    @property
    def _afectadas(self) -> list[dict]:
        hass = self.coordinator.hass
        lat, lon = hass.config.latitude, hass.config.longitude
        if lat is None or lon is None:
            return []
        return affected_alerts(float(lat), float(lon), self._alertas())

    @property
    def is_on(self) -> bool:
        return bool(self._afectadas)

    @property
    def extra_state_attributes(self):
        afectadas = self._afectadas
        if not afectadas:
            return None
        return {
            "fenomenos": sorted({str(a.get("fenomeno")) for a in afectadas if a.get("fenomeno")}),
            "detalle": [
                {
                    "fenomeno": a.get("fenomeno"),
                    "probabilidad": a.get("probabilidad"),
                    "comienzo": a.get("comienzo"),
                    "finalizacion": a.get("finalizacion"),
                    "descripcion": a.get("descripcion"),
                    "zonas": departments_from_alert(a),
                }
                for a in afectadas
            ],
            "coordenadas_hogar": [
                self.coordinator.hass.config.latitude,
                self.coordinator.hass.config.longitude,
            ],
            "fuente": "INUMET (inumet.gub.uy)",
            "fuente_url": "https://www.inumet.gub.uy",
        }