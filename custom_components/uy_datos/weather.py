"""Entidad weather con pronóstico diario de INUMET (equivalente a la de inumet_uruguay)."""
from __future__ import annotations

from datetime import time, timedelta

from homeassistant.components.weather import (
    Forecast,
    WeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfPressure, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    CONF_INUMET_STATION,
    CONF_INUMET_ZONE,
    CONF_MODULES,
    DOMAIN,
    MANUFACTURER,
    MODULE_INUMET,
    NAME,
    VERSION,
)
from .coordinator import UyDatosCoordinator

# Códigos estadoTiempo de INUMET -> condiciones estándar de HA.
CONDITION_MAP = {
    "1": "sunny",
    "2": "partlycloudy",
    "3": "partlycloudy",
    "4": "cloudy",
    "5": "cloudy",
    "6": "cloudy",
    "7": "rainy",
    "8": "fog",
    "9": "partlycloudy",
    "10": "lightning",
    "11": "lightning-rainy",
    "12": "windy",
    "13": "cloudy",
    "14": "fog",
    "15": "fog",
    "16": "fog",
    "17": "snowy",
    "18": "exceptional",
    "19": "windy-variant",
    "20": "clear-night",
    "21": "partlycloudy",
    "22": "partlycloudy",
    "23": "rainy",
    "24": "cloudy",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    modules = set(entry.options.get(CONF_MODULES, entry.data.get(CONF_MODULES, [])))
    coordinator: UyDatosCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    if MODULE_INUMET in modules:
        async_add_entities([UyDatosWeather(coordinator, entry)])


def _f(value) -> float | None:
    if value in (None, "", "-", " ", "variable"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class UyDatosWeather(CoordinatorEntity[UyDatosCoordinator], WeatherEntity):
    """Clima actual + pronóstico diario de la zona INUMET configurada."""

    _attr_has_entity_name = True
    _attr_name = "Clima"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.KNOTS
    _attr_attribution = "Datos proporcionados por INUMET"
    _attr_supported_features = WeatherEntityFeature.FORECAST_DAILY

    def __init__(self, coordinator: UyDatosCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_weather"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{MODULE_INUMET}")},
            name=f"{NAME} — Inumet",
            manufacturer=MANUFACTURER,
            sw_version=VERSION,
            model=MODULE_INUMET,
        )

    # -- datos base ---------------------------------------------------
    def _inumet(self) -> dict:
        return (self.coordinator.data or {}).get("inumet") or {}

    def _station(self) -> dict | None:
        estado = self._inumet().get("estado_actual") or {}
        station_id = self._entry.options.get(CONF_INUMET_STATION) or self._entry.data.get(
            CONF_INUMET_STATION
        )
        for item in estado.get("estaciones", []):
            if str(item.get("id")) == str(station_id):
                return item
        return None

    def _zone_id(self) -> str | None:
        zone = self._entry.options.get(CONF_INUMET_ZONE) or self._entry.data.get(
            CONF_INUMET_ZONE
        )
        return str(zone) if zone else None

    def _day(self, day_offset: int) -> dict | None:
        pronostico = self._inumet().get("pronostico") or {}
        zone = self._zone_id()
        for item in pronostico.get("items", []):
            if str(item.get("zonaId")) == zone and item.get("diaMasN") == day_offset:
                return item
        return None

    # -- propiedades weather -----------------------------------------
    @property
    def available(self) -> bool:
        return super().available and bool(self._inumet())

    @property
    def condition(self) -> str | None:
        today = self._day(0)
        if today:
            return CONDITION_MAP.get(str(today.get("estadoTiempo")))
        return None

    @property
    def native_temperature(self) -> float | None:
        station = self._station()
        return _f((station or {}).get("temperatura"))

    @property
    def native_pressure(self) -> float | None:
        station = self._station()
        return _f((station or {}).get("presion"))

    @property
    def humidity(self) -> float | None:
        station = self._station()
        return _f((station or {}).get("humedad"))

    @property
    def native_wind_speed(self) -> float | None:
        station = self._station()
        return _f((station or {}).get("intViento"))

    @property
    def wind_bearing(self) -> float | None:
        station = self._station()
        return _f((station or {}).get("dirViento"))

    @property
    def native_temperature_high(self) -> float | None:
        today = self._day(0)
        return _f((today or {}).get("tempMax"))

    @property
    def native_temperature_low(self) -> float | None:
        today = self._day(0)
        return _f((today or {}).get("tempMin"))

    def _forecast_items(self) -> list[dict]:
        """Días futuros de la zona, ordenados y con fecha ISO local."""
        pronostico = self._inumet().get("pronostico") or {}
        zone = self._zone_id()
        start = dt_util.parse_date(pronostico.get("inicioPronostico") or "")
        if not start or not zone:
            return []
        days = sorted(
            (i for i in pronostico.get("items", []) if str(i.get("zonaId")) == zone),
            key=lambda i: i.get("diaMasN", 0),
        )
        out = []
        for item in days:
            offset = int(item.get("diaMasN", 0) or 0)
            date = start + timedelta(days=offset)
            out.append(
                {
                    "fecha": date.isoformat(),
                    "dia": item.get("grupo"),
                    "dia_corto": item.get("grupoCorto"),
                    "temp_max": item.get("tempMax"),
                    "temp_min": item.get("tempMin"),
                    "estado_tiempo": item.get("estadoTiempo"),
                    "condicion": CONDITION_MAP.get(str(item.get("estadoTiempo"))),
                    "subgrupos": item.get("subgrupos") or [],
                }
            )
        return out

    def _handle_coordinator_update(self) -> None:
        """Reenvía el forecast a los suscriptores cuando cambian los datos."""
        super()._handle_coordinator_update()
        self.hass.async_create_task(self.async_update_listeners(None))

    async def async_forecast_daily(self) -> list[Forecast] | None:
        """Pronóstico diario estándar de HA (día, temp máx/mín y condición)."""
        days = self._forecast_items()
        if not days:
            return None
        forecasts: list[Forecast] = []
        for day in days:
            naive = dt_util.dt.datetime.combine(
                dt_util.parse_date(day["fecha"]) or dt_util.now().date(), time.min
            )
            forecasts.append(
                {
                    "datetime": naive.replace(tzinfo=dt_util.DEFAULT_TIME_ZONE).isoformat(),
                    "native_temperature": _f(day["temp_max"]),
                    "native_templow": _f(day["temp_min"]),
                    "condition": day["condicion"],
                }
            )
        return forecasts

    @property
    def extra_state_attributes(self) -> dict:
        """El pronóstico completo (textos, vientos y subgrupos) como atributo."""
        return {
            "zona": self._day(0).get("zonaLarga") if self._day(0) else None,
            "inicio_pronostico": (self._inumet().get("pronostico") or {}).get(
                "inicioPronostico"
            ),
            "publicado": (self._inumet().get("pronostico") or {}).get("fechaPublicacion"),
            "pronostico_diario": self._forecast_items(),
            "fuente": "INUMET (inumet.gub.uy)",
            "fuente_url": "https://www.inumet.gub.uy",
        }