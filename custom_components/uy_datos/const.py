"""Constantes de la integración Datos Uruguay."""
from __future__ import annotations

DOMAIN = "uy_datos"
NAME = "Datos Uruguay"
VERSION = "0.4.4"
MANUFACTURER = "matbott & 🤖"

# Módulos (se habilitan en el config flow)
CONF_MODULES = "modules"
MODULE_INUMET = "inumet"
MODULE_PLAYAS = "playas"
MODULE_PLUVIOMETROS = "pluviometros"
MODULE_BOYA = "boya"
MODULE_COTIZACIONES = "cotizaciones"
MODULE_COMBUSTIBLES = "combustibles"
MODULE_SUPERGAS = "supergas"
MODULE_PEAJES = "peajes"
MODULE_TARIFAS_UTE = "tarifas_ute"
MODULE_NOVEDADES = "novedades"

ALL_MODULES = [
    MODULE_INUMET,
    MODULE_PLAYAS,
    MODULE_PLUVIOMETROS,
    MODULE_BOYA,
    MODULE_COTIZACIONES,
    MODULE_COMBUSTIBLES,
    MODULE_SUPERGAS,
    MODULE_PEAJES,
    MODULE_TARIFAS_UTE,
    MODULE_NOVEDADES,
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

# datosUruguay — API pública JSON (CC BY 4.0, requiere atribución)
DATOSUY_BASE_URL = "https://datosuruguay.com/api/v1"
DATOSUY_LPG = "lpg-prices"
DATOSUY_TOLL = "toll-prices"
DATOSUY_ELECTRICITY = "electricity-tariffs"
DATOSUY_UPDATES = "updates"
DATOSUY_ATTRIBUTION = "Datos de datosUruguay.com"

# Operador/estaciones de cada fuente (para el atributo "fuente" de cada módulo)
SOURCE_INUMET = "INUMET (inumet.gub.uy)"
SOURCE_PLAYAS = "Intendencia de Montevideo — PCI (pci.montevideo.gub.uy)"
SOURCE_PLUVIOMETROS = "Intendencia de Montevideo — Datos Abiertos (ckan-data.montevideo.gub.uy)"
SOURCE_BOYA = "Intendencia de Montevideo — Datos Abiertos (ckan-data.montevideo.gub.uy)"
SOURCE_COTIZACIONES = "Banco República (brou.com.uy)"
SOURCE_COMBUSTIBLES = "ANCAP (ancap.com.uy)"
SOURCE_SUPERGAS = "datosUruguay.com (ANCAP)"
SOURCE_PEAJES = "datosUruguay.com (MTOP)"
SOURCE_TARIFAS_UTE = "datosUruguay.com (UTE)"
SOURCE_NOVEDADES = "datosUruguay.com"
SOURCE_URLS = {
    MODULE_INUMET: "https://www.inumet.gub.uy",
    MODULE_PLAYAS: "https://pci.montevideo.gub.uy/playas/",
    MODULE_PLUVIOMETROS: "https://ckan-data.montevideo.gub.uy/vistas/pluviometros_dia_actual",
    MODULE_BOYA: "https://ckan-data.montevideo.gub.uy/dataset/intendencia-montevideo-boya-meteorologica",
    MODULE_COTIZACIONES: "https://www.brou.com.uy/cotizaciones",
    MODULE_COMBUSTIBLES: "https://www.ancap.com.uy/10564/5/historico-precios-combustibles.html",
    MODULE_SUPERGAS: "https://datosuruguay.com/supergas",
    MODULE_PEAJES: "https://datosuruguay.com/peajes",
    MODULE_TARIFAS_UTE: "https://datosuruguay.com/tarifa-electrica",
    MODULE_NOVEDADES: "https://datosuruguay.com/actualizaciones",
}