"""Sensores de Datos Uruguay: se crean solo los de los módulos habilitados."""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_INUMET_STATION,
    CONF_MODULES,
    CONF_PLAYA,
    CONF_PLUVIOMETRO,
    DATOSUY_ATTRIBUTION,
    DOMAIN,
    MANUFACTURER,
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
    NAME,
    SOURCE_BOYA,
    SOURCE_COMBUSTIBLES,
    SOURCE_COTIZACIONES,
    SOURCE_INUMET,
    SOURCE_NOVEDADES,
    SOURCE_PEAJES,
    SOURCE_PLAYAS,
    SOURCE_PLUVIOMETROS,
    SOURCE_SUPERGAS,
    SOURCE_TARIFAS_UTE,
    SOURCE_URLS,
    VERSION,
)
from .coordinator import UyDatosCoordinator

_LOGGER = logging.getLogger(__name__)

INUMET_CURRENCY = "UYU"


SOURCE_BY_MODULE = {
    MODULE_INUMET: SOURCE_INUMET,
    MODULE_PLAYAS: SOURCE_PLAYAS,
    MODULE_PLUVIOMETROS: SOURCE_PLUVIOMETROS,
    MODULE_BOYA: SOURCE_BOYA,
    MODULE_COTIZACIONES: SOURCE_COTIZACIONES,
    MODULE_COMBUSTIBLES: SOURCE_COMBUSTIBLES,
    MODULE_SUPERGAS: SOURCE_SUPERGAS,
    MODULE_PEAJES: SOURCE_PEAJES,
    MODULE_TARIFAS_UTE: SOURCE_TARIFAS_UTE,
    MODULE_NOVEDADES: SOURCE_NOVEDADES,
}


def _f(value) -> float | None:
    try:
        return float(value) if value not in (None, "", "-") else None
    except (TypeError, ValueError):
        return None


class UyDatosSensor(CoordinatorEntity[UyDatosCoordinator], SensorEntity):
    """Sensor genérico de Datos Uruguay."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: UyDatosCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
        module: str,
        unit: str | None = None,
        device_class: SensorDeviceClass | None = None,
        icon: str | None = None,
        state_class=None,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._key = key
        self._module = module
        self._attr_name = name
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_icon = icon
        self._attr_state_class = state_class
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{module}")},
            name=f"{NAME} — {module.capitalize()}",
            manufacturer=MANUFACTURER,
            sw_version=VERSION,
            model=module,
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def _own_attributes(self):
        """Atributos específicos de cada subclase (se sobreescribe)."""
        return {}

    @property
    def extra_state_attributes(self):
        """Atributos propios + fuente de cada módulo (atribución)."""
        attrs = dict(self._own_attributes or {})
        if self._module:
            attrs["fuente"] = SOURCE_BY_MODULE.get(self._module)
            attrs["fuente_url"] = SOURCE_URLS.get(self._module)
        if self._module in (MODULE_SUPERGAS, MODULE_PEAJES, MODULE_TARIFAS_UTE, MODULE_NOVEDADES):
            attrs["atribucion"] = DATOSUY_ATTRIBUTION
        return attrs

    @property
    def native_value(self):
        raise NotImplementedError


def _inumet_station(coordinator: UyDatosCoordinator, entry: ConfigEntry) -> dict | None:
    data = coordinator.data or {}
    inumet = data.get("inumet") or {}
    estado = inumet.get("estado_actual") or {}
    station_id = entry.options.get(CONF_INUMET_STATION) or entry.data.get(CONF_INUMET_STATION)
    for item in estado.get("estaciones", []):
        if str(item.get("id")) == str(station_id):
            return item
    return None


def _inumet_serie(coordinator: UyDatosCoordinator, entry: ConfigEntry) -> dict[str, list]:
    """Devuelve la serie horaria de la estación elegida: variable -> valores."""
    data = coordinator.data or {}
    inumet = data.get("inumet") or {}
    serie = inumet.get("serie") or {}
    if not serie:
        return {}
    station_id = str(entry.options.get(CONF_INUMET_STATION) or entry.data.get(CONF_INUMET_STATION))
    stations = serie.get("estaciones", [])
    idx = next(
        (i for i, s in enumerate(stations) if str(s.get("id")) == station_id),
        None,
    )
    if idx is None:
        return {}
    variables = [v.get("idStr") for v in serie.get("variables", [])]
    out: dict[str, list] = {}
    for name, obs in zip(variables, serie.get("observaciones", [])):
        datos = obs.get("datos", [])
        if idx < len(datos):
            out[name] = datos[idx]
    return out


class InumetSensor(UyDatosSensor):
    """Cada variable es un sensor; la serie horaria se usa como atributo extra."""

    def __init__(
        self,
        coordinator,
        entry,
        key: str,
        name: str,
        unit: str | None,
        field: str,
        device_class: SensorDeviceClass | None = None,
        state_class: SensorStateClass | None = SensorStateClass.MEASUREMENT,
        icon: str | None = None,
    ):
        super().__init__(
            coordinator, entry, key, name, MODULE_INUMET, unit, device_class, icon, state_class
        )
        self._field = field

    @property
    def native_value(self):
        station = _inumet_station(self.coordinator, self._entry)
        if not station:
            return None
        value = station.get(self._field)
        if value in (None, "", "-", " "):
            return None
        # Los campos numéricos vienen como str; el resto (cielo) se mantiene texto.
        if self._field not in ("textotiempoPresente",):
            return _f(value)
        return value

    @property
    def _own_attributes(self):
        station = _inumet_station(self.coordinator, self._entry)
        serie = _inumet_serie(self.coordinator, self._entry)
        attrs = {"estacion_id": (station or {}).get("id")}
        if serie:
            attrs["serie_horaria"] = {k: v[-3:] for k, v in serie.items() if isinstance(v, list)}
        inumet = (self.coordinator.data or {}).get("inumet") or {}
        pronostico = inumet.get("pronostico") or {}
        attrs["pronostico_actualizado"] = pronostico.get("fechaPublicacion")
        attrs["actualizado"] = pronostico.get("fechaGeneracion")
        return attrs


class PronosticoSensor(UyDatosSensor):
    """Temp. mín/máx/estado del día para la zona configurada."""

    def __init__(
        self,
        coordinator,
        entry,
        key: str,
        name: str,
        field: str | None,
        unit=None,
        device_class: SensorDeviceClass | None = None,
        icon: str | None = None,
    ):
        super().__init__(
            coordinator,
            entry,
            key,
            name,
            MODULE_INUMET,
            unit,
            device_class,
            icon,
            SensorStateClass.MEASUREMENT,
        )
        self._field = field

    def _today(self) -> dict | None:
        inumet = (self.coordinator.data or {}).get("inumet") or {}
        pronostico = inumet.get("pronostico") or {}
        zone = str(self._entry.options.get("inumet_zone") or self._entry.data.get("inumet_zone") or "")
        for item in pronostico.get("items", []):
            if str(item.get("zonaId")) == zone and item.get("diaMasN") == 0:
                return item
        return None

    @property
    def native_value(self):
        today = self._today()
        if not today:
            return None
        if self._field is None:
            return today.get("estadoTiempo")
        return today.get(self._field)

    @property
    def _own_attributes(self):
        today = self._today()
        if not today:
            return None
        return {
            "zona": today.get("zonaLarga"),
            "grupo": today.get("grupo"),
            "subgrupos": today.get("subgrupos"),
        }


class PlayaSensor(UyDatosSensor):
    """Estado de la playa elegida: bandera sanitaria, color y ocupación."""

    def __init__(self, coordinator, entry, key: str, name: str):
        super().__init__(
            coordinator, entry, key, name, MODULE_PLAYAS, icon="mdi:beach", state_class=None
        )

    @property
    def icon(self) -> str:
        value = self.native_value
        if value == "apta":
            return "mdi:beach"
        if value == "no_apta":
            return "mdi:beach-off"
        return "mdi:beach"

    def _casilla(self) -> dict | None:
        data = (self.coordinator.data or {}).get("playas") or {}
        playa = self._entry.options.get(CONF_PLAYA) or self._entry.data.get(CONF_PLAYA)
        features = data.get("features") or []
        for feature in features:
            props = feature.get("properties") or {}
            if str(props.get("beach", "")).lower() == str(playa).lower():
                return props
        return None

    @property
    def native_value(self):
        casilla = self._casilla()
        if not casilla:
            return None
        health = str(casilla.get("healthFlag", "")).lower()
        return "no_apta" if health == "true" else "apta"

    @property
    def _own_attributes(self):
        casilla = self._casilla()
        if not casilla:
            return None
        safety = str(casilla.get("safetyFlag") or "").lower()
        color_bandera = {
            "green": "verde",
            "yellow": "amarilla",
            "red": "roja",
            "black": "negra",
            "noData": "sin dato",
        }.get(safety, safety or None)
        return {
            "playa": casilla.get("beachName"),
            "casilla": casilla.get("name"),
            "apta": str(casilla.get("healthFlag", "")).lower() != "true",
            "causa": casilla.get("healthFlagCauseDesc") or None,
            "detalle": casilla.get("healthFlagCauseLongDesc") or None,
            "vence": casilla.get("healthFlagExpiration"),
            # Color de la bandera de prevención (verde/amarilla/roja/negra)
            "bandera_color": color_bandera,
            "bandera_raw": safety or None,
            "bandera_vence": casilla.get("safetyFlagExpiration"),
            "ocupacion": casilla.get("occupationIndex"),
            "ocupacion_desc": casilla.get("occupationIndexDesc") or None,
            "direccion": casilla.get("address"),
            "link": casilla.get("beachLink"),
        }


class PlayaDetalleSensor(UyDatosSensor):
    """Resumen legible del estado de la playa (texto en el estado, todo el detalle)."""

    def __init__(self, coordinator, entry, key: str, name: str):
        super().__init__(
            coordinator, entry, key, name, MODULE_PLAYAS, icon="mdi:beach", state_class=None
        )

    def _casilla(self) -> dict | None:
        data = (self.coordinator.data or {}).get("playas") or {}
        playa = self._entry.options.get(CONF_PLAYA) or self._entry.data.get(CONF_PLAYA)
        for feature in data.get("features") or []:
            props = feature.get("properties") or {}
            if str(props.get("beach", "")).lower() == str(playa).lower():
                return props
        return None

    @property
    def native_value(self) -> str | None:
        c = self._casilla()
        if not c:
            return None
        apta = str(c.get("healthFlag", "")).lower() != "true"
        color = {
            "green": "verde",
            "yellow": "amarilla",
            "red": "roja",
            "black": "negra",
            "noData": "sin dato",
        }.get(str(c.get("safetyFlag") or "").lower(), "sin dato")
        causa = c.get("healthFlagCauseDesc") or ""
        if apta:
            return f"Apta · bandera {color}"
        return f"No apta · {causa} · bandera {color}" if causa else f"No apta · bandera {color}"

    @property
    def _own_attributes(self):
        c = self._casilla()
        if not c:
            return None
        return {
            "playa": c.get("beachName"),
            "casilla": c.get("name"),
            "apta": str(c.get("healthFlag", "")).lower() != "true",
            "causa": c.get("healthFlagCauseDesc") or None,
            "detalle": c.get("healthFlagCauseLongDesc") or None,
            "vence": c.get("healthFlagExpiration"),
            "bandera_color": {
                "green": "verde",
                "yellow": "amarilla",
                "red": "roja",
                "black": "negra",
                "noData": "sin dato",
            }.get(str(c.get("safetyFlag") or "").lower(), None),
            "bandera_vence": c.get("safetyFlagExpiration"),
            "ocupacion": c.get("occupationIndex"),
            "direccion": c.get("address"),
            "link": c.get("beachLink"),
        }


class PluviometroSensor(UyDatosSensor):
    """Precipitación acumulada del día en la estación elegida (mm)."""

    def __init__(self, coordinator, entry, key: str, name: str):
        super().__init__(
            coordinator,
            entry,
            key,
            name,
            MODULE_PLUVIOMETROS,
            unit="mm",
            device_class=SensorDeviceClass.PRECIPITATION,
            icon="mdi:weather-rainy",
            state_class=SensorStateClass.TOTAL_INCREASING,
        )

    def _rows(self) -> list[dict]:
        rows = (self.coordinator.data or {}).get("pluviometros") or []
        station = self._entry.options.get(CONF_PLUVIOMETRO) or self._entry.data.get(CONF_PLUVIOMETRO)
        return [r for r in rows if r.get("estacion_id") == station]

    @property
    def native_value(self):
        rows = self._rows()
        if not rows:
            return None
        total = sum(_f(r.get("precipitacion")) or 0 for r in rows)
        return round(total, 2)

    @property
    def _own_attributes(self):
        rows = self._rows()
        if not rows:
            return None
        last = rows[-1]
        return {
            "estacion": last.get("estacion_descripcion"),
            "ultima_lectura": last.get("fecha_medida"),
            "estado": last.get("estado_medida"),
            "mediciones": len(rows),
        }


class BoyaSensor(UyDatosSensor):
    """Boya meteorológica: valores si hay datos, None si la fuente viene vacía."""

    def __init__(
        self,
        coordinator,
        entry,
        key: str,
        name: str,
        variable: str,
        field: str,
        unit=None,
        device_class: SensorDeviceClass | None = None,
        icon: str | None = None,
    ):
        super().__init__(
            coordinator, entry, key, name, MODULE_BOYA, unit, device_class, icon,
            SensorStateClass.MEASUREMENT,
        )
        self._variable = variable
        self._field = field

    def _row(self) -> dict | None:
        rows = ((self.coordinator.data or {}).get("boya") or {}).get(self._variable) or []
        return rows[-1] if rows else None

    @property
    def native_value(self):
        row = self._row()
        if not row:
            return None
        return _f(row.get(self._field))


class CotizacionSensor(UyDatosSensor):
    """Compra o venta de una moneda según el BROU."""

    def __init__(self, coordinator, entry, key: str, name: str, moneda: str, field: str = "venta"):
        super().__init__(
            coordinator,
            entry,
            key,
            name,
            MODULE_COTIZACIONES,
            unit="UYU",
            device_class=SensorDeviceClass.MONETARY,
            icon="mdi:cash" if field == "venta" else "mdi:cash-arrow-left",
            state_class=None,
        )
        self._moneda = moneda
        self._field = field

    def _data(self) -> dict | None:
        cot = (self.coordinator.data or {}).get("cotizaciones") or {}
        return cot.get(self._moneda)

    @property
    def native_value(self):
        data = self._data()
        return data.get(self._field) if data else None

    @property
    def _own_attributes(self):
        data = self._data()
        if not data:
            return None
        return {"compra": data.get("compra"), "venta": data.get("venta"), "moneda": self._moneda}


class CombustibleSensor(UyDatosSensor):
    """Precio vigente de un combustible ANCAP ($/l o $/kg)."""

    def __init__(self, coordinator, entry, key: str, name: str, producto: str, unit="$/l"):
        super().__init__(
            coordinator,
            entry,
            key,
            name,
            MODULE_COMBUSTIBLES,
            unit=unit,
            icon="mdi:gas-station",
            state_class=None,
        )
        self._producto = producto

    @property
    def _entry_data(self) -> dict | None:
        return (self.coordinator.data or {}).get("combustibles") or {}

    @property
    def native_value(self):
        vigente = self._entry_data.get("vigente") or {}
        return vigente.get(self._producto)

    @property
    def _own_attributes(self):
        data = self._entry_data
        vigente = data.get("vigente") or {}
        anterior = data.get("anterior") or {}
        return {
            "fecha": vigente.get("fecha"),
            "anterior_fecha": anterior.get("fecha"),
            "anterior": anterior.get(self._producto),
        }


# Descripción legible de cada serie de datosUruguay (atributo "descripcion")
UTE_DESCRIPTIONS = {
    "trdh_offpeak": "Tarifa Residencial Doble Horaria — fuera de punta",
    "trdh_peak": "Tarifa Residencial Doble Horaria — punta",
    "trs_tier1": "Tarifa Residencial Simple — tramo 1 (hasta 100 kWh)",
    "trs_tier2": "Tarifa Residencial Simple — tramo 2 (101 a 200 kWh)",
    "trs_tier3": "Tarifa Residencial Simple — tramo 3 (más de 200 kWh)",
    "trth_flat": "Tarifa Residencial Triple Horaria — horario plano",
    "trth_peak": "Tarifa Residencial Triple Horaria — punta",
    "trth_valley": "Tarifa Residencial Triple Horaria — valle",
}
DESCRIPCIONES = {
    MODULE_TARIFAS_UTE: UTE_DESCRIPTIONS,
    MODULE_PEAJES: {
        "basica": "Peaje — tarifa básica",
        "sucive": "Peaje — tarifa SUCIVE",
        "telepeaje": "Peaje — tarifa de telepeaje",
    },
    MODULE_SUPERGAS: {
        "supergas": "Supergás — precio de venta al público (ANCAP)",
    },
}


class DatoUySensor(UyDatosSensor):
    """Precio/tarifa de una serie de datosUruguay (supergás, peajes, UTE)."""

    def __init__(
        self,
        coordinator,
        entry,
        key: str,
        name: str,
        module: str,
        bucket: str,
        series: str,
        unit: str,
        icon: str,
    ):
        super().__init__(
            coordinator,
            entry,
            key,
            name,
            module,
            unit=unit,
            icon=icon,
            state_class=None,
        )
        self._bucket = bucket
        self._series = series

    def _row(self) -> dict | None:
        bucket = (self.coordinator.data or {}).get(self._bucket) or {}
        latest = bucket.get("latest") or {}
        row = latest.get(self._series)
        return row if isinstance(row, dict) else None

    @property
    def native_value(self):
        row = self._row()
        return _f(row.get("value")) if row else None

    @property
    def _own_attributes(self):
        row = self._row()
        if not row:
            return None
        bucket = (self.coordinator.data or {}).get(self._bucket) or {}
        meta = bucket.get("meta") or {}
        attrs = {
            "fecha": row.get("date"),
            "anterior": row.get("previous"),
            "anterior_fecha": row.get("previous_date"),
            "serie": self._series,
            "descripcion": DESCRIPCIONES.get(self._module, {}).get(self._series),
            "unidad": meta.get("unit"),
            "frecuencia": meta.get("frequency"),
            "actualizado": meta.get("last_updated"),
        }
        return attrs


class NovedadSensor(UyDatosSensor):
    """Última novedad publicada por datosUruguay (título en el estado)."""

    def __init__(self, coordinator, entry, key: str, name: str):
        super().__init__(
            coordinator,
            entry,
            key,
            name,
            MODULE_NOVEDADES,
            icon="mdi:newspaper-variant-outline",
            state_class=None,
        )

    def _novedad(self) -> dict | None:
        return ((self.coordinator.data or {}).get("novedades") or {}).get("latest")

    @property
    def native_value(self):
        nov = self._novedad()
        if not nov:
            return None
        return nov.get("title")

    @property
    def _own_attributes(self):
        nov = self._novedad()
        if not nov:
            return None
        items = ((self.coordinator.data or {}).get("novedades") or {}).get("items") or []
        return {
            "resumen": nov.get("summary"),
            "publicado": nov.get("published_at"),
            "url": nov.get("url"),
            "pagina": nov.get("page_url"),
            "tema": nov.get("topic"),
            "valor": nov.get("value"),
            "valor_anterior": nov.get("previous_value"),
            "cambio_pct": nov.get("change_pct"),
            "slug": nov.get("slug"),
            # últimas novedades para automatizaciones / feed
            "ultimas": [
                {
                    "titulo": it.get("title"),
                    "publicado": it.get("published_at"),
                    "url": it.get("url"),
                    "tema": it.get("topic"),
                }
                for it in items[:10]
            ],
        }


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Crea los sensores de los módulos habilitados."""
    coordinator: UyDatosCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    modules = set(entry.options.get(CONF_MODULES, entry.data.get(CONF_MODULES, [])))
    entities: list = []

    if MODULE_INUMET in modules:
        entities += [
            InumetSensor(
                coordinator, entry, "temp", "Temperatura", "°C", "temperatura",
                SensorDeviceClass.TEMPERATURE, icon="mdi:thermometer",
            ),
            InumetSensor(
                coordinator, entry, "humedad", "Humedad", "%", "humedad",
                SensorDeviceClass.HUMIDITY, icon="mdi:water-percent",
            ),
            InumetSensor(
                coordinator, entry, "presion", "Presión", "hPa", "presion",
                SensorDeviceClass.ATMOSPHERIC_PRESSURE, icon="mdi:gauge",
            ),
            InumetSensor(
                coordinator, entry, "viento", "Viento", "kn", "intViento",
                SensorDeviceClass.WIND_SPEED, icon="mdi:weather-windy",
            ),
            InumetSensor(
                coordinator, entry, "rafaga", "Ráfaga", "kn", "intRafaga",
                SensorDeviceClass.WIND_SPEED, icon="mdi:weather-windy-variant",
            ),
            InumetSensor(
                coordinator, entry, "dir_viento", "Dirección del viento", "°", "dirViento",
                None, icon="mdi:compass",
            ),
            InumetSensor(
                coordinator, entry, "rocio", "Punto de rocío", "°C", "temperaturaPuntoRocio",
                SensorDeviceClass.TEMPERATURE, icon="mdi:water-thermometer",
            ),
            InumetSensor(
                coordinator, entry, "visibilidad", "Visibilidad", "km", "visibilidad",
                SensorDeviceClass.DISTANCE, icon="mdi:eye",
            ),
            InumetSensor(
                coordinator, entry, "cielo", "Cielo", None, "textotiempoPresente",
                None, icon="mdi:weather-partly-cloudy", state_class=None,
            ),
            PronosticoSensor(
                coordinator, entry, "pron_temp_max", "Pronóstico máx", "tempMax", "°C",
                device_class=SensorDeviceClass.TEMPERATURE, icon="mdi:thermometer-chevron-up",
            ),
            PronosticoSensor(
                coordinator, entry, "pron_temp_min", "Pronóstico mín", "tempMin", "°C",
                device_class=SensorDeviceClass.TEMPERATURE, icon="mdi:thermometer-chevron-down",
            ),
            PronosticoSensor(
                coordinator, entry, "pron_estado", "Pronóstico", None, None,
                icon="mdi:weather-partly-cloudy",
            ),
        ]

    if MODULE_PLAYAS in modules:
        entities.append(PlayaSensor(coordinator, entry, "playa_estado", "Playa"))
        entities.append(
            PlayaDetalleSensor(coordinator, entry, "playa_detalle", "Estado de la playa")
        )

    if MODULE_PLUVIOMETROS in modules:
        entities.append(PluviometroSensor(coordinator, entry, "pluvio_total", "Lluvia del día"))

    if MODULE_BOYA in modules:
        entities += [
            BoyaSensor(
                coordinator, entry, "boya_oleaje", "Boya oleaje", "oleaje", "oleaje",
                icon="mdi:waves",
            ),
            BoyaSensor(
                coordinator, entry, "boya_presion", "Boya presión", "presion", "presion",
                unit="hPa",
                device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
                icon="mdi:gauge",
            ),
        ]

    if MODULE_COTIZACIONES in modules:
        entities += [
            # venta (entidad histórica) + compra, separadas
            CotizacionSensor(coordinator, entry, "dolar", "Dólar venta", "Dólar", "venta"),
            CotizacionSensor(coordinator, entry, "dolar_compra", "Dólar compra", "Dólar", "compra"),
            CotizacionSensor(coordinator, entry, "euro", "Euro venta", "Euro", "venta"),
            CotizacionSensor(coordinator, entry, "euro_compra", "Euro compra", "Euro", "compra"),
            CotizacionSensor(coordinator, entry, "ui", "Unidad Indexada venta", "Unidad Indexada", "venta"),
        ]

    if MODULE_COMBUSTIBLES in modules:
        entities += [
            CombustibleSensor(coordinator, entry, "super95", "Súper 95", "Super 95-30S"),
            CombustibleSensor(coordinator, entry, "premium97", "Premium 97", "Premium 97 30S"),
            CombustibleSensor(coordinator, entry, "gasoil50", "Gasoil 50S", "Gasoil 50S"),
            CombustibleSensor(coordinator, entry, "gasoil10", "Gasoil 10S", "Gasoil 10S"),
        ]

    if MODULE_SUPERGAS in modules:
        entities.append(
            DatoUySensor(
                coordinator, entry, "supergas", "Supergás", MODULE_SUPERGAS, "supergas",
                "supergas", unit="$/kg", icon="mdi:gas-cylinder",
            )
        )

    if MODULE_PEAJES in modules:
        for key, name, series, icon in (
            ("peaje_basica", "Peaje básica", "basica", "mdi:boom-gate"),
            ("peaje_sucive", "Peaje SUCIVE", "sucive", "mdi:boom-gate"),
            ("peaje_telepeaje", "Peaje telepeaje", "telepeaje", "mdi:boom-gate"),
        ):
            entities.append(
                DatoUySensor(
                    coordinator, entry, key, name, MODULE_PEAJES, "peajes",
                    series, unit="$", icon=icon,
                )
            )

    if MODULE_TARIFAS_UTE in modules:
        for key, name, series in (
            ("ute_trdh_offpeak", "UTE TRDH fuera de punta", "trdh_offpeak"),
            ("ute_trdh_peak", "UTE TRDH punta", "trdh_peak"),
            ("ute_trs_tier1", "UTE TRS tramo 1", "trs_tier1"),
            ("ute_trs_tier2", "UTE TRS tramo 2", "trs_tier2"),
            ("ute_trs_tier3", "UTE TRS tramo 3", "trs_tier3"),
            ("ute_trth_flat", "UTE TRTH plano", "trth_flat"),
            ("ute_trth_peak", "UTE TRTH punta", "trth_peak"),
            ("ute_trth_valley", "UTE TRTH valle", "trth_valley"),
        ):
            entities.append(
                DatoUySensor(
                    coordinator, entry, key, name, MODULE_TARIFAS_UTE, "tarifas_ute",
                    series, unit="$/kWh", icon="mdi:lightning-bolt",
                )
            )

    if MODULE_NOVEDADES in modules:
        entities.append(NovedadSensor(coordinator, entry, "novedad", "Novedad datosUruguay"))

    async_add_entities(entities)