# Interfaz USB del Monitor de ECG (TD II – UTN FRBA)

Dos usos en la misma ventana:

- **En vivo:** muestra en la PC, en tiempo real, el ECG y los parámetros que el
  equipo muestra en su pantalla. El equipo se conecta por su USB propio (USB OTG
  FS, full speed) y Windows lo ve como un puerto serie: **Dispositivo serie USB
  (COMx)**, sin instalar drivers.
- **Archivo:** abre los registros que el equipo graba en la microSD
  (`ECG_nnnn.CSV`) o que la interfaz graba en la PC, para revisarlos (sección 4).

![Interfaz en modo demo](captura_demo.png)

## 1. Instalación (una sola vez)

Python 3.10 o posterior. En una terminal (o en la terminal de Antigravity),
dentro de esta carpeta:

```
pip install -r requirements.txt
```

## 2. Uso

```
python ecg_monitor_usb.py
```

1. Conectar el cable USB del equipo a la PC (ver la conexión más abajo).
2. En **Puerto** aparece primero `ECG TD2 (USB)`. Si no aparece, tocar **↻**.
3. **Conectar**. El trazo avanza a la izquierda y el panel se actualiza 10 veces por segundo.
4. **● Grabar CSV** guarda lo recibido en `registros_pc/ECG_PC_<fecha>_<hora>.csv`.

Otras formas de arrancar:

```
python ecg_monitor_usb.py --puerto COM5                     conecta directo
python ecg_monitor_usb.py --archivo F:\ECG_0005.CSV         abre un registro de la SD
python ecg_monitor_usb.py --archivo F:\ECG_0005.CSV --desde 120
python ecg_monitor_usb.py --demo                            sin placa: simula el envío USB con ECG_0003.CSV
```

En Antigravity: abrir esta carpeta, abrir `ecg_monitor_usb.py` y ejecutarlo con
el botón ▶ (o escribir los comandos de arriba en su terminal).

## 3. Qué muestra

| Zona | Contenido |
|---|---|
| Gráfico | Últimos 5 s de ECG en mV sobre papel de ECG (cuadro grande 0,2 s × 0,5 mV). Triángulos rojos = ondas R detectadas por el equipo. |
| Estado | OK, RUIDO, LEAD OFF, APAGADO o alarma de FC (FC BAJA / FC ALTA), igual que el encabezado del equipo. |
| Parámetros | FC, R-R, QRS, onda R y VAR con su rango normal y NORMAL / ALTO / BAJO. Sin señal confiable muestran `---`. |
| Abajo | Líneas recibidas, líneas con error y bloques perdidos (deben quedar en 0). |

La casilla **Invertir** da vuelta el trazo si los electrodos están colocados al revés.

## 4. Ver los registros de la microSD

![Registro de la SD abierto](captura_archivo.png)

1. Apagar la grabación en el equipo (MENÚ > GRABAR = NO, o APAGAR) para que el
   archivo quede cerrado, sacar la microSD y ponerla en el lector de la PC.
2. **Abrir archivo SD…**: el diálogo arranca directamente en la tarjeta si
   encuentra archivos `ECG_*.CSV` en una unidad extraíble. También abre los
   `ECG_PC_*.csv` de `registros_pc` y los registros viejos (sin `sqi` o con `adc`).
3. Controles:

| Control | Qué hace |
|---|---|
| **▶ Reproducir / ❚❚ Pausa** | Avanza el registro como si fuera en vivo. Al final se detiene; otra vez ▶ vuelve a empezar. |
| **Velocidad** | x1 (tiempo real), x2, x5 o x10. |
| **◀ 5 s / 5 s ▶** | Retrocede o adelanta una ventana. |
| **◀ Evento / Evento ▶** | Centra el evento anterior o siguiente marcado con MARCAR EVENTO del menú (línea amarilla punteada). |
| Barra | Arrastrar o hacer clic para ir a cualquier momento. El reloj muestra la posición / duración. |
| Tendencia (gráfico de abajo) | FC de todo el registro, un punto por segundo, con la franja normal 60–100 lpm en verde y los eventos en amarillo. Clic para ir a ese momento. La línea blanca es el cursor. |
| **✕ Cerrar archivo** | Vuelve al modo en vivo. |

El **cursor** es el borde derecho del gráfico de ECG: el panel muestra los
valores que tenía el equipo en ese instante (FC, R-R, QRS y onda R salen del
archivo; VAR R-R se calcula en la PC con las últimas 6 ondas R, igual que el equipo).

Arriba del panel se ve el resumen del registro: duración, eventos, FC media /
mínima / máxima, porcentaje de señal confiable, latidos y el **índice de ruido**.

### Índice de ruido

Es la variación típica de la señal entre una muestra y la siguiente, en µV
(mediana de los desvíos, solo con señal confiable: los QRS casi no la afectan).
Sirve para **comparar registros entre sí**, por ejemplo con y sin el cable USB
a la PC, o con electrodos nuevos y usados. Comparar siempre con el mismo filtro
(FIR o IIR), porque el filtro cambia cuánto ruido deja pasar. Valores medidos:
`ECG_0003` 8,4 µV (sin USB); registros de la PC del 15/12: 4,7 a 13,1 µV (con USB).

## 5. Protocolo (texto, una línea por mensaje, CR LF)

Cada 100 ms el equipo manda:

| Línea | Contenido |
|---|---|
| `E,<base>,<v0>,…,<v24>` | 25 muestras de ECG filtrado en counts (250 Hz; 1365 counts = 1 mV). `base` = número de la primera muestra: si salta, se perdieron bloques. |
| `P,<fc>,<rr>,<qrs>,<r>,<var>,<reg>,<sqi>,<cc>,<lead>,<med>,<pausa>,<rec>,<alarma>,<filtro>` | Parámetros de la pantalla. `r` en centésimas de mV; los demás campos son 0/1 (ver `Core/Inc/ecg_usb.h`). |
| `B,<r>` | Latido válido nuevo: número de muestra de la onda R. |
| `I,ECG_TD2,1,250,1365` | Identificación (cada 2 s): versión del protocolo, frecuencia de muestreo y escala. |

Como es texto, también se puede mirar con cualquier terminal serie (PuTTY,
monitor serie de Arduino, etc.).

## 6. Conexión del USB a la placa

| Cable USB | Color típico | Nucleo-F446RE |
|---|---|---|
| D+ | verde | **PA12** – CN10 pin 12 |
| D− | blanco | **PA11** – CN10 pin 14 |
| GND | negro | **GND** – CN10 pin 9 |
| +5 V (VBUS) | rojo | **sin conectar** (aislarlo) |

La placa se sigue alimentando por el USB del ST-LINK: si además se conectara el
+5 V del segundo cable, habría dos fuentes de 5 V en paralelo. D+ y D− deben ser
cables cortos (menos de 15 cm) y, si se puede, trenzados entre sí.

## 7. Problemas frecuentes

| Síntoma | Causa probable |
|---|---|
| No aparece el puerto `ECG TD2` | D+ y D− invertidos, falta el GND, o el firmware sin USB. |
| Windows dice "Dispositivo USB desconocido" | Reloj del USB impreciso: en el equipo, MENÚ > DIAGNÓSTICO debe decir `RELOJ HSE ST-LINK`. Si dice `HSI INTERNO`, la placa no recibe los 8 MHz del ST-LINK. |
| "Acceso denegado" al conectar | Otro programa tiene el puerto abierto. |
| El panel muestra `---` | El equipo no tiene señal confiable (mismo criterio que su pantalla). |
| "bloques perdidos" aumenta | La PC no lee a tiempo (otro programa pesado); no afecta al equipo. |
| El archivo de la SD no abre o le faltan los últimos segundos | Se sacó la tarjeta grabando: el equipo guarda cada 1 s, así que se pierde como máximo el último segundo. Una fila cortada al final se descarta sola. |
| El trazo en la PC se ve con más ruido que en el equipo | La PC muestra 5 s seguidos, incluida la línea de base entre latidos; la pantalla del equipo, un latido. Para comparar de verdad, usar el índice de ruido (sección 4). |
