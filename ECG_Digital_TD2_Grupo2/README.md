# Monitor de ECG digital de una derivación

Proyecto integrador de **Técnicas Digitales II** — UTN FRBA, curso R4001, 2026. Grupo 2: Facundo Costarelli, Christian Butkus y Maximiliano Montenegro.

Monitor de electrocardiograma de una derivación basado en la placa **NUCLEO-F446RE** (STM32F446RE) y el front-end analógico **AD8232**. El firmware corre sobre **FreeRTOS**, filtra la señal con **CMSIS-DSP**, detecta los latidos (Pan-Tompkins + Hamilton-Tompkins con índice de calidad de señal), muestra el ECG en una pantalla TFT ILI9341 de 2,4", se maneja con un teclado de 4 teclas, graba en una tarjeta **microSD** y envía los datos a una PC por **USB HID** (sin puerto COM ni drivers), donde una interfaz en Python muestra el ECG en vivo.

El hardware existe en dos montajes con el mismo firmware: los módulos interconectados con cables y los mismos módulos sobre un **shield de interconexión** propio (PCB de una cara diseñada en KiCad). También se diseñó un gabinete para impresión 3D.

![Equipo montado sobre el shield](05_Fotos/02_equipo_con_shield/shield_vista_superior.jpg)

## Contenido

| Carpeta | Contenido |
|---|---|
| `01_Documentacion` | Informe final, anexo de código, manuales de ingeniería, reparaciones y usuario, y un resumen de todos para imprimir (PDF y Word). En `fuentes` están los textos y scripts con los que se generan. |
| `02_Firmware` | Proyecto de STM32CubeIDE 1.19 (`.ioc` de CubeMX incluido). En `binario` está el `.elf` compilado. |
| `03_Software_PC` | `interfaz_usb`: interfaz gráfica en Python (ECG en vivo por USB y visor de registros de la microSD). `analisis_python`: scripts de análisis y validación del detector. |
| `04_Hardware` | Shield de interconexión (archivo de KiCad y vistas), gabinete (FreeCAD y STL) y esquemas de conexionado. |
| `05_Fotos` | Fotos del prototipo cableado, del equipo sobre el shield, del gabinete, de las pantallas y de la interfaz de PC. Las versiones procesadas tienen fondo blanco; los originales están en `originales`. |
| `06_Videos` | Videos de demostración en español (`ESP`) y en inglés (`ENG`). |

## Videos

| N.º | Video | Duración | YouTube |
|---|---|---|---|
| 1 | Equipo, microSD e interfaz de PC | 4:04 | [youtu.be/kh6FAXs7zkY](https://youtu.be/kh6FAXs7zkY) |
| 2 | Recorrido por el teclado, los menús y la interfaz de PC | 11:58 | [youtu.be/25jH-ipq0aA](https://youtu.be/25jH-ipq0aA) |
| 3 | Insumos y preparación | 2:07 | [youtu.be/3hZmCh_mFsk](https://youtu.be/3hZmCh_mFsk) |
| 4 | Colocación de los electrodos | 1:19 | [youtu.be/VBcKKKHl7Q0](https://youtu.be/VBcKKKHl7Q0) |
| 5 | Equipo montado sobre el shield | 0:38 | [youtu.be/kSacya3A-mw](https://youtu.be/kSacya3A-mw) |
| 6 | USB como HID, sin puerto COM | 2:31 | [youtu.be/qqE6gA-ZsUk](https://youtu.be/qqE6gA-ZsUk) |
| 7 | microSD, parte 1: grabación | 2:12 | [youtu.be/vyzX6hb3i48](https://youtu.be/vyzX6hb3i48) |
| 8 | microSD, parte 2: lectura | 2:18 | [youtu.be/9oG5k7-r5pc](https://youtu.be/9oG5k7-r5pc) |

En los videos 1 a 5 la PC se conecta por puerto COM (USB CDC). Después, a pedido de la cátedra, la comunicación se pasó a USB HID: los videos 6 a 8 son de esa versión.

El video 2 se recomprimió para quedar por debajo del límite de 100 MB por archivo de GitHub; la versión de calidad completa es la de YouTube. Los videos 6 a 8 están solo en YouTube. Los videos en inglés están en esta carpeta y en [YouTube](https://www.youtube.com/playlist?list=PLTE4PkWQHF54).

## Uso rápido

**Firmware.** Abrir `02_Firmware/C_FreeRTOS_Digital_ECG_Monitor_DSP` en STM32CubeIDE 1.19 (File → Import → Existing Projects), compilar en Debug y grabar con Run. El código propio está en los módulos `Core/Src/ecg_*.c` y en los bloques `USER CODE` de los archivos generados por CubeMX.

**Interfaz de PC.**

```
cd 03_Software_PC/interfaz_usb
pip install -r requirements.txt
python ecg_monitor_usb.py          # con el equipo conectado por USB
python ecg_monitor_usb.py --demo   # sin el equipo
```

**Conexiones.** El equipo se alimenta por el mini-USB del ST-LINK, que además entrega el reloj de 8 MHz del que se obtienen los 48 MHz del USB. Los datos van por el USB del STM32 (PA12 = D+ en CN10-12, PA11 = D− en CN10-14, GND); VBUS de ese conector no se conecta. El detalle de pines está en el Informe final y en el Manual de ingeniería.

**Documentación.** Ver `01_Documentacion/fuentes/LEEME.md`.

## Advertencia

Es un prototipo educativo. No es un dispositivo médico ni tiene aislamiento galvánico: con electrodos colocados en una persona debe alimentarse desde una notebook a batería o un power bank.
