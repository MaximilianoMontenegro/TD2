# Shield de interconexión v1

| Archivo | Contenido |
|---|---|
| `ECG_Shield_v1.kicad_sch` | Esquemático (KiCad 10), tal como se diseñó. |
| `ECG_Shield_v1.kicad_pcb` | PCB de una cara (B.Cu), 100 × 100 mm, con plano de masa. |
| `ECG_Shield_v1_esquematico.png` | Esquemático dibujado para la documentación. |
| `ECG_Shield_v1_layout.png` | Pistas y conectores vistos desde arriba. |
| `ECG_Shield_v1_3D_cara_cobre.png`, `captura_kicad_*.jpg` | Vistas de KiCad. |

## Diferencias entre el esquemático y el PCB

El PCB es el que se fabricó. En el esquemático faltan algunas conexiones que sí están en el PCB, y el dibujo de la documentación (`ECG_Shield_v1_esquematico.png`) ya las incluye:

- J7 (ficha USB) no tiene cables a sus etiquetas: en el PCB, VBUS → E5V, D+ → USB_DP, D− → USB_DM y GND/malla → GND.
- C1 y C2 no están conectados: en el PCB van entre E5V y GND. En la placa armada C2 es un electrolítico de 10 µF (el esquemático dice 4,7 µF).
- J6 (CN7) tiene 4 pines, pero la huella es 2×3: el pin 6 es E5V y el 5 (VDD) queda libre.
- J8 (CN10-12 y CN10-14, D+ y D−) está en el PCB pero no en el esquemático.
- La nota de anchos de pista no coincide con el PCB: 1,5 mm para 3V3 y E5V, 0,8 mm para D+ y D−, 0,7 mm para el resto, y GND como plano.

## Errores conocidos de la versión 1

- La huella de J7 tiene los pines intercambiados de a pares: VBUS queda en D− y GND en D+. En el equipo se reemplazó por una ficha USB hembra cableada solo a D+, D− y GND.
- J8 quedó corrido un paso (2,54 mm) respecto de CN10-12/14.
- VBUS → E5V no sirve sin cambiar el puente JP5 de la Nucleo, y el ST-LINK debe seguir conectado porque entrega el reloj. En la versión 2 conviene no conectar VBUS.
