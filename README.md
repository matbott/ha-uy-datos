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

## Instalación

### HACS (repositorio personalizado)
1. HACS → Integraciones → ⋯ → **Repositorios personalizados**.
2. URL: `https://github.com/matbott/ha-uy-datos` → categoría **Integración**.
3. Instalar y reiniciar Home Assistant.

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

## Notas de las fuentes

- **INUMET**: los archivos viven bajo `www.inumet.gub.uy/reportes/...` y las rutas vigentes se descubren con `android/info_recursosV5.json`; si una ruta cambia, la integración la redescubre cada 6 h. Las velocidades de viento vienen en **nudos**. La serie horaria (`datos_inumet_ui_publica.mch`) se usa como respaldo de las condiciones actuales y como atributo.
- **Playas**: `healthFlag: "true"` significa **no apta** (bandera sanitaria); la causa suele ser "Lluvias" con vencimiento a 24 h. `safetyFlag` es el color de bandera de prevención.
- **Boya**: los CSV existen en el catálogo pero pueden venir **vacíos** (así estaban al construir la integración). Los sensores quedan como no disponibles hasta que la fuente publique.
- **Cotizaciones**: se parsea la tabla HTML del BROU; si cambian el markup, el sensor queda sin valor (no se rompe).
- **Combustibles**: se parsea la tabla "Histórico precios combustibles" de ANCAP, que publica el vigente en la primera fila. El decreto mensual de PEP se publica en impo.com.uy y es otro número (precio ex planta), no el de surtidor.

## Estado

Esqueleto funcional `0.1.0`: config flow con módulos, coordinador, sensores y binary sensor de alertas. Los parsers HTML (BROU/ANCAP) y la serie horaria INUMET están probados contra las respuestas reales en un host sin HA; falta validación dentro de una instancia de HA y pulir las opciones de configuración.
