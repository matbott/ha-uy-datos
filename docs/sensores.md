# Sensores

## INUMET (módulo `inumet`)

### Entidad climate/weather

| Entidad | Dato |
|--|--|
| `weather.datos_uruguay_clima` | Condición actual (de la estación), temperatura, presión, humedad, viento, dirección y **pronóstico diario de 7 días** de la zona elegida. Atributos: `zona`, `inicio_pronostico`, `publicado`, `pronostico_diario` (texto, vientos y subgrupos Mañana / Tarde-Noche por día). |

| Entidad | Unidad | Dato |
|--|--|--|
| Temperatura | °C | `temperatura` de la estación elegida — icono `mdi:thermometer` |
| Humedad | % | `humedad` |
| Presión | hPa | `presion` (a nivel del mar) |
| Viento | kn | `intViento` — **nudos** |
| Ráfaga | kn | `intRafaga` |
| Dirección del viento | ° | `dirViento` |
| Punto de rocío | °C | `temperaturaPuntoRocio` |
| Visibilidad | km | `visibilidad` |
| Cielo | — | `textotiempoPresente` (texto) |
| Pronóstico máx / mín | °C | `tempMax` / `tempMin` del día, zona elegida |
| Pronóstico | — | `estadoTiempo` del día, zona elegida |
| **Alerta meteorológica** (binary_sensor) | — | `on` si hay advertencias o avisos vigentes; atributos con fenómeno, probabilidad, vigencia y zonas |

Atributos extra en los sensores INUMET: `serie_horaria` (últimas 3 marcas por variable desde `datos_inumet_ui_publica.mch`), `pronostico_actualizado`, `actualizado`, `estacion_id`.

> El binary sensor de alertas es nacional por ahora: informa las advertencias vigentes y lista las zonas afectadas, pero no filtra por la localidad de tu casa.

## Imágenes (módulo `inumet`)

| Entidad | Icono | Fuente |
|--|--|--|
| `image.datos_uruguay_inumet_mapa_de_alertas` | `mdi:alert-outline` | `mapaMergeNombreImagen` en `pathImagen` de `advGral.mch`; si no hay advertencias, mapa estático base |
| `image.datos_uruguay_inumet_mapa_de_indice_uv` | `mdi:sun-wireless-outline` | `reportes/geonetcast/uv.json` → última `iuvmax_*.webp` |
| `image.datos_uruguay_inumet_mapa_de_peligro_de_incendio_fwi` | `mdi:fire` | `reportes/fwi/FWI_YYYY_MM_DD.png` (hoy, ayer, anteayer: el día en curso puede faltar) |

## Sensores binarios adicionales

| Entidad | Estado | Atributos |
|--|--|--|
| `binary_sensor.datos_uruguay_inumet_alerta_me_afecta` | `on` si el punto del hogar cae dentro de un polígono de advertencia | `fenomenos`, `detalle` (fenómeno, probabilidad, vigencia, descripción, departamentos), `coordenadas_hogar` |

Coordenadas del hogar = `latitude`/`longitude` de la configuración de HA. `afectado` también aparece como atributo del binario nacional.

## Playas (módulo `playas`)

| Entidad | Estado | Atributos |
|--|--|--|
| Playa | `apta` / `no_apta` | `causa`, `detalle`, `vence`, `bandera_color`, `ocupacion`, `ocupacion_desc`, `direccion`, `playa`, `casilla` |

## Pluviómetros (módulo `pluviometros`)

| Entidad | Unidad | Dato |
|--|--|--|
| Lluvia del día | mm | suma de `precipitacion` de las lecturas del día para la estación elegida |

Atributos: `estacion`, `ultima_lectura`, `estado`, `mediciones`.

## Boya (módulo `boya`)

| Entidad | Dato |
|--|--|
| Boya oleaje | última fila del CSV de oleaje |
| Boya presión | última fila del CSV de presión |

Si el CSV viene vacío (situación actual de la fuente), la entidad queda sin valor y no se rompe.

## Cotizaciones (módulo `cotizaciones`)

| Entidad | Estado | Atributos |
|--|--|--|
| Dólar, Euro, Unidad Indexada | `venta` en UYU | `compra`, `venta`, `moneda` |

## Combustibles (módulo `combustibles`)

| Entidad | Unidad | Dato |
|--|--|--|
| Súper 95, Premium 97, Gasoil 50S, Gasoil 10S | $/l | precio vigente de ANCAP |

Atributos: `fecha` (vigencia), `anterior_fecha`, `anterior` (precio anterior).