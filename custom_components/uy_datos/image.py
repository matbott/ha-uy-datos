"""Mapas de INUMET como entidades image: alertas, índice UV y peligro de incendio (FWI)."""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.components.image import ImageEntity, ImageEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    CONF_MODULES,
    DOMAIN,
    INUMET_BASE_URL,
    MANUFACTURER,
    MODULE_INUMET,
    NAME,
    VERSION,
)
from .coordinator import UyDatosCoordinator

_LOGGER = logging.getLogger(__name__)

STATIC_MAP_TEMPLATE = (
    "https://maps.googleapis.com/maps/api/staticmap"
    "?center=-32.65925,-55.79090&zoom=7&size=570x630"
)


def _with_cache_buster(url: str, buster: str | None) -> str:
    if not buster:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}v={buster}"


def _select_alert_payload(data: dict) -> dict | None:
    """advGral si tiene advertencias; si no, avisoGral (avisos especiales)."""
    adv_gral = data.get("adv_gral") or {}
    avisos = data.get("avisos") or {}
    if adv_gral.get("advertencias"):
        return adv_gral
    if avisos.get("advertencias"):
        return avisos
    return adv_gral or avisos or None


def _alert_map_url(data: dict) -> str | None:
    """URL del mapa de alertas publicado por INUMET (con cache-buster estable)."""
    payload = _select_alert_payload(data)
    if not payload:
        return None
    if payload.get("advertencias"):
        img = payload.get("mapaMergeNombreImagen")
        path = payload.get("pathImagen") or "reportes/riesgo/img/"
        # Prioridad: la imagen que publica el feed (sin la key de Google).
        if img and path:
            return _with_cache_buster(f"{INUMET_BASE_URL}/{path.strip('/')}/{img}", img)
        base = payload.get("mapaMerge")
        if base:
            return _with_cache_buster(base, payload.get("mapaMergeNombreImagen"))
        return None
    # Sin advertencias: mapa estático limpio con la key que publica INUMET.
    base = payload.get("mapaMerge") or ""
    if base:
        from urllib.parse import parse_qs, urlsplit

        key = (parse_qs(urlsplit(base).query).get("key") or [None])[0]
        if key:
            return f"{STATIC_MAP_TEMPLATE}&key={key}"
    return None


def _alert_last_updated(data: dict) -> datetime | None:
    payload = _select_alert_payload(data)
    if not payload or not payload.get("fechaActualizacion"):
        return None
    return dt_util.parse_datetime(str(payload["fechaActualizacion"]).replace(" ", "T"))


def _fwi_url_and_date(data: dict) -> tuple[str | None, datetime | None]:
    """FWI: INUMET publica FWI_YYYY_MM_DD.png; puede faltar el día en curso."""
    candidates = data.get("fwi_candidates") or []
    for date_str, url in candidates:
        if url:
            parsed = dt_util.parse_datetime(f"{date_str}T00:00:00")
            if parsed is not None:
                parsed = parsed.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE)
            return url, parsed
    return None, None


def _uv_url_and_date(data: dict) -> tuple[str | None, datetime | None]:
    url = data.get("latest_uv_url")
    if not url:
        return None, None
    try:
        parts = url.split("_")
        stamp = parts[-2] + parts[-1].split(".")[0]
        utc = datetime.strptime(stamp, "%Y%j%H%M").replace(
            tzinfo=dt_util.UTC
        )
        return url, dt_util.as_local(utc)
    except (IndexError, ValueError):
        return url, None


@dataclass(frozen=True, kw_only=True)
class UyDatosImageDescription(ImageEntityDescription):
    key: str
    name: str
    icon: str
    url_fn: Callable[[dict], str | None]
    last_updated_fn: Callable[[dict], datetime | None]


IMAGE_DESCRIPTIONS: tuple[UyDatosImageDescription, ...] = (
    UyDatosImageDescription(
        key="alert_map",
        name="Mapa de alertas",
        icon="mdi:alert-outline",
        url_fn=_alert_map_url,
        last_updated_fn=_alert_last_updated,
    ),
    UyDatosImageDescription(
        key="fwi_map",
        name="Mapa de peligro de incendio (FWI)",
        icon="mdi:fire",
        url_fn=lambda data: _fwi_url_and_date(data)[0],
        last_updated_fn=lambda data: _fwi_url_and_date(data)[1],
    ),
    UyDatosImageDescription(
        key="uv_map",
        name="Mapa de índice UV",
        icon="mdi:sun-wireless-outline",
        url_fn=lambda data: _uv_url_and_date(data)[0],
        last_updated_fn=lambda data: _uv_url_and_date(data)[1],
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    modules = set(entry.options.get(CONF_MODULES, entry.data.get(CONF_MODULES, [])))
    if MODULE_INUMET not in modules:
        return
    coordinator: UyDatosCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        UyDatosImage(hass, coordinator, entry, description)
        for description in IMAGE_DESCRIPTIONS
    )


class UyDatosImage(CoordinatorEntity[UyDatosCoordinator], ImageEntity):
    """Imagen publicada por INUMET, refrescada con el coordinador."""

    _attr_has_entity_name = True

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: UyDatosCoordinator,
        entry: ConfigEntry,
        description: UyDatosImageDescription,
    ) -> None:
        super().__init__(coordinator)
        ImageEntity.__init__(self, hass)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_name = description.name
        self._attr_icon = description.icon
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{MODULE_INUMET}")},
            name=f"{NAME} — Inumet",
            manufacturer=MANUFACTURER,
            sw_version=VERSION,
            model=MODULE_INUMET,
        )

    def _inumet(self) -> dict:
        return (self.coordinator.data or {}).get("inumet") or {}

    @property
    def image_url(self) -> str | None:
        data = self._inumet()
        if not data:
            return None
        try:
            return self.entity_description.url_fn(data)
        except Exception:  # noqa: BLE001 - una URL rota no debe tumbar la entidad
            _LOGGER.debug("No se pudo resolver la URL de %s", self.entity_description.key)
            return None

    @property
    def image_last_updated(self) -> datetime | None:
        data = self._inumet()
        if not data:
            return None
        try:
            return self.entity_description.last_updated_fn(data)
        except Exception:  # noqa: BLE001
            return None

    @callback
    def _handle_coordinator_update(self) -> None:
        # Si cambió la URL, ImageEntity debe volver a descargarla: descarta la
        # imagen cacheada (self._cached_image) además de refrescar la fecha.
        if self.image_url != getattr(self, "_cached_url", None):
            self._cached_url = self.image_url
            self._cached_image = None
            self._attr_image_last_updated = self.image_last_updated
        super()._handle_coordinator_update()