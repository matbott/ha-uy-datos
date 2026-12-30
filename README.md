# Datos Uruguay para Home Assistant

Integración personalizada que reúne **datos públicos de Uruguay** en un solo lugar, con módulos que se habilitan desde el config flow.

## Módulos

| Módulo | Fuente | Qué entrega | Auth |
|--|--|--|--|
| **INUMET** | `www.inumet.gub.uy` (mismos feeds de su app móvil) | Observaciones de estación, pronóstico por zona, alertas y avisos, serie horaria de 72 h | no |
| **Playas** | `pci.montevideo.gub.uy/playas/api/*` | Estado de la playa: bandera sanitaria, causa, vencimiento, color, ocupación | no |
| **Pluviómetros** | `ckan-data.montevideo.gub.uy/vistas/pluviometros_dia_actual` | Lluvia acumulada del día en la estación elegida (17 estaciones) | no |
| **Boya** | `ckan-data.montevideo.gub.uy/vistas/boya_*` | Oleaje, presión, precipitación y corriente de la boya meteorológica | no |
| **Cotizaciones** | `www.brou.com.uy/cotizaciones` | Dólar, Euro, Unidad Indexada (compra/venta) | no |
| **Combustibles** | `www.ancap.com.uy` (histórico oficial) | Súper 95, Premium 97, Gasoil 50S/10S vigentes | no |
| **Supergás** | `datosuruguay.com/api/v1/lpg-prices` (ANCAP) | Precio del supergás $/kg | no |
| **Peajes** | `datosuruguay.com/api/v1/toll-prices` (MTOP) | Básica, SUCIVE, telepeaje ($) | no |
| **Tarifas UTE** | `datosuruguay.com/api/v1/electricity-tariffs` (UTE) | 8 tarifas residenciales $/kWh (TRDH/TRS/TRTH) | no |
| **Novedades** | `datosuruguay.com/api/v1/updates` | Última novedad (título en el estado) + resumen, link, tema y lista de las últimas 10 | no |

## Instalación

### HACS (recomendado)
1. HACS → Integraciones → **Explorar y descargar**.
2. Buscá **Datos Uruguay** y abrilo.
3. **Descargar** y reiniciar Home Assistant.

> Si tu versión de HACS aún no lo muestra en la lista: HACS → Integraciones → ⋯ → **Repositorios personalizados** → `https://github.com/matbott/ha-uy-datos` (categoría **Integración**) y luego instalalo.

### Manual
Copiá `custom_components/uy_datos` a `<config>/custom_components/uy_datos` y reiniciá.

## Configuración

**Ajustes → Dispositivos y servicios → Añadir integración → Datos Uruguay**.

El primer paso elige los módulos (multi-selección) y el intervalo de actualización. Las fuentes de cada módulo se piden en los pasos siguientes:

- **INUMET**: estación (posición actual + serie horaria) y zona de pronóstico (7 zonas).
- **Playas**: una de las 19 playas con casilla.
- **Pluviómetros**: una de las 17 estaciones de Montevideo.

Opciones posteriores (módulos e intervalo) se editan desde el botón **Configurar** de la entrada.

> El límite de llamadas de Montevideo API (10 rpm) no aplica acá: los datos de playas y pluviómetros se leen de la plataforma PCI y del CKAN de la IM, que son públicos y sin clave. El módulo de ómnibus queda fuera a propósito.

## Sensores

Ver `docs/sensores.md` para la lista completa y detalles de cada uno.

- **Entidad `weather`** (`weather.datos_uruguay_clima`): clima actual de la estación INUMET elegida y **pronóstico diario** (7 días) de la zona configurada, compatible con el forecast de HA y con las tarjetas de clima. Los textos y vientos por mañana/tarde-noche van como atributo `pronostico_diario`.
- Cada sensor tiene **icono MDI propio** (`mdi:thermometer`, `mdi:water-percent`, `mdi:gauge`, `mdi:weather-windy`, `mdi:beach`, `mdi:cash`, `mdi:gas-station`, …) y su `device_class`/`state_class` cuando corresponde.
- Icono de la integración en `custom_components/uy_datos/brand/` (256 y 512 px), como pide la guía de brand assets de Home Assistant.

## Mapas e imagen

Con el módulo INUMET se crean tres entidades `image`, actualizadas con el coordinador:

| Entidad | Imagen |
|--|--|
| `image.datos_uruguay_inumet_mapa_de_alertas` | Mapa de advertencias vigente (imagen que publica INUMET en `advGral.mch`/`avisoGral.mch`); sin advertencias cae a un mapa base limpio |
| `image.datos_uruguay_inumet_mapa_de_indice_uv` | Último mapa UV del visualizador de INUMET (`iuvmax_*`) |
| `image.datos_uruguay_inumet_mapa_de_peligro_de_incendio_fwi` | `FWI_YYYY_MM_DD.png` del día en curso o del último disponible |

## ¿Me afecta la advertencia?

El `binary_sensor` **"Alerta me afecta"** evalúa con geometría (ray-casting) si las coordenadas del hogar (configuración de HA) caen dentro de algún polígono `coordsPoligonos` de las advertencias vigentes. Se activa solo cuando la alerta realmente cubre tu zona, no con cualquier alerta nacional.

```yaml
automation:
  - alias: Inumet alerta me afecta
    trigger:
      - platform: state
        entity_id: binary_sensor.datos_uruguay_inumet_alerta_me_afecta
        to: "on"
    action:
      - service: notify.telegram
        data:
          message: >-
            ⚠️ Alerta INUMET: {{ state_attr('binary_sensor.datos_uruguay_inumet_alerta_me_afecta','fenomenos') | join(', ') }}
            {{ state_attr('binary_sensor.datos_uruguay_inumet_alerta_me_afecta','detalle') }}
          data:
            photo:
              url: /api/image_proxy/image.datos_uruguay_inumet_mapa_de_alertas
              caption: Mapa de alertas vigente
```

El atributo `fenomenos_afectados` del binario nacional y `detalle` del binario "me afecta" traen fenómeno, probabilidad, vigencia, descripción y departamentos.

## Notas de las fuentes

- **INUMET**: los archivos viven bajo `www.inumet.gub.uy/reportes/...` y las rutas vigentes se descubren con `android/info_recursosV5.json`; si una ruta cambia, la integración la redescubre cada 6 h. Las velocidades de viento vienen en **nudos**. La serie horaria (`datos_inumet_ui_publica.mch`) se usa como respaldo de las condiciones actuales y como atributo.
- **Playas**: `healthFlag: "true"` significa **no apta** (bandera sanitaria); la causa suele ser "Lluvias" con vencimiento a 24 h. `safetyFlag` es el color de bandera de prevención.
- **Boya**: los CSV existen en el catálogo pero pueden venir **vacíos** (así estaban al construir la integración). Los sensores quedan como no disponibles hasta que la fuente publique.
- **Cotizaciones**: se parsea la tabla HTML del BROU; si cambian el markup, el sensor queda sin valor (no se rompe).
- **Combustibles**: se parsea la tabla "Histórico precios combustibles" de ANCAP, que publica el vigente en la primera fila. El decreto mensual de PEP se publica en impo.com.uy y es otro número (precio ex planta), no el de surtidor.

## Atribución de fuentes

Cada entidad expone `fuente` y `fuente_url` (p. ej. `INUMET (inumet.gub.uy)`, `Banco República (brou.com.uy)`, `datosUruguay.com (ANCAP)`). Los módulos que usan la API de [datosUruguay](https://datosuruguay.com/api) (supergás, peajes, tarifas UTE y novedades) incluyen además `atribucion: "Datos de datosUruguay.com"`, como pide su licencia CC BY 4.0.

## Estructura (apta para HACS)

```
custom_components/uy_datos/
  __init__.py  api.py  coordinator.py  config_flow.py  const.py
  sensor.py  binary_sensor.py  weather.py  parsers.py
  manifest.json  strings.json  translations/{en,es,es-419}.json
  brand/icon.png  brand/icon@2x.png
hacs.json
.github/workflows/{hacs.yaml,hassfest.yml}
docs/sensores.md
```

Cumple los requisitos de HACS para integraciones: una sola integración bajo `custom_components/`, `manifest.json` con `domain`, `documentation`, `issue_tracker`, `codeowners`, `name` y `version`, y carpeta `brand/` con `icon.png`. Workflows de validación (`hacs/action` y `hassfest`) incluidos.

## Estado

`0.2.0`: config flow con módulos, coordinador, sensores con iconos, binary sensor de alertas y entidad weather con pronóstico diario. Probado en Home Assistant 2026.12 con los 6 módulos activos.