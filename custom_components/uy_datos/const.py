"""Constantes de la integración Datos Uruguay."""
from __future__ import annotations

DOMAIN = "uy_datos"
NAME = "Datos Uruguay"
VERSION = "0.1.0"
MANUFACTURER = "matbott & 🤖"

# Módulos (se habilitan en el config flow)
CONF_MODULES = "modules"
MODULE_INUMET = "inumet"
MODULE_PLAYAS = "playas"
MODULE_PLUVIOMETROS = "pluviometros"
MODULE_BOYA = "boya"
MODULE_COTIZACIONES = "cotizaciones"
MODULE_COMBUSTIBLES = "combustibles"

ALL_MODULES = [
    MODULE_INUMET,
    MODULE_PLAYAS,
    MODULE_PLUVIOMETROS,
    MODULE_BOYA,
    MODULE_COTIZACIONES,
    MODULE_COMBUSTIBLES,
]

# Opciones por módulo
CONF_INUMET_STATION = "inumet_station"
CONF_INUMET_ZONE = "inumet_zone"
CONF_PLAYA = "playa"
CONF_PLUVIOMETRO = "pluviometro"
CONF_COTIZACIONES = "cotizaciones"

DEFAULT_UPDATE_INTERVAL = 15  # minutos
CONF_UPDATE_INTERVAL = "update_interval"

# INUMET (mismos feeds públicos que su app móvil)
INUMET_BASE_URL = "https://www.inumet.gub.uy"
INUMET_INFO_RESOURCES = "android/info_recursosV5.json"
INUMET_ESTADO_ACTUAL = "reportes/estadoActual/estadoActualV2.mch"
INUMET_SERIE_HORARIA = "reportes/estadoActual/datos_inumet_ui_publica.mch"
INUMET_PRONOSTICO = "reportes/pronosticos/pronosticoV4.json"
INUMET_ALERTAS = "reportes/riesgo/advGral.mch"
INUMET_AVISOS = "reportes/riesgo/avisoGral.mch"
INUMET_ESTACIONES = "reportes/estaciones/estaciones.mch"

# Montevideo — plataforma PCI (sin autenticación)
PCI_BASE_URL = "https://pci.montevideo.gub.uy/playas"
PCI_CASILLAS = "api/casillas"
PCI_PLAYAS = "api/playas"
PCI_CLIMA = "api/clima"

# Montevideo — datos abiertos (CKAN)
CKAN_BASE_URL = "https://ckan-data.montevideo.gub.uy"
PLUVIOMETROS_URL = f"{CKAN_BASE_URL}/vistas/pluviometros_dia_actual?format=csv"
BOYA_URLS = {
    "presion": f"{CKAN_BASE_URL}/vistas/boya_meteorologica_presion?format=csv",
    "precipitacion": f"{CKAN_BASE_URL}/vistas/boya_meteorologica_precipitacion?format=csv",
    "oleaje": f"{CKAN_BASE_URL}/vistas/boya_meteorologica_oleaje?format=csv",
    "corriente": f"{CKAN_BASE_URL}/vistas/boya_meteorologica_corriente?format=csv",
}

# Cotizaciones (BROU) y combustibles (ANCAP)
BROU_URL = "https://www.brou.com.uy/cotizaciones"
ANCAP_URL = "https://www.ancap.com.uy/10564/5/historico-precios-combustibles.html"
