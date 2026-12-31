!caratula
!indice 2

# Introducción

Este manual reúne la documentación técnica del **Monitor de ECG digital de una derivación** desarrollado como proyecto integrador de Técnicas Digitales II: principio de funcionamiento, esquemas, dispositivos, comunicaciones, cálculos de dimensionamiento, consumos, porciones de código relevantes, cronograma, costos y problemas resueltos. El análisis completo de los algoritmos y las pruebas está en el **Informe final**, y el código comentado función por función en el **Anexo de código**.

!tab especif | Especificaciones principales. | 2.4,4.2
| Característica | Valor |
| Derivación | 1 (derivación I: LA − RA), electrodo de referencia RL con RLD |
| Front-end | AD8232: ganancia ≈ 1100, banda analógica 0,5 – 40 Hz, detección de electrodo suelto |
| Conversión | ADC de 12 bits a 2 kHz, promedio de 8 → 250 muestras/s |
| Procesamiento | Pasa-altos 0,5 Hz; pasa-bajos FIR 83 coef. (o notch 50 Hz + IIR); detector Pan-Tompkins / Hamilton-Tompkins; índice de calidad |
| Parámetros | FC, R-R, QRS, onda R, variabilidad; alarmas de FC configurables |
| Pantalla | TFT 2,4" 240 × 320 ILI9341, bus paralelo 8080 |
| Interfaz de usuario | Teclado de membrana 1×4 con teclas soft y menú |
| Registro | microSD FAT32 por SPI, CSV a 250 Hz, ≈ 25 MB por hora |
| Comunicación con PC | USB 2.0 Full Speed, clase HID (sin drivers ni puerto COM), interfaz en Python |
| Alimentación | 5 V USB, ≈ 150 – 250 mA (estimado) |
| Sistema operativo | FreeRTOS (CMSIS-RTOS v2), 5 tareas de aplicación |
| Uso de CPU | 1,6 % en el peor caso medido |
| Montaje | Módulos interconectados por cables, o sobre el shield propio de 100 × 100 mm (una cara) |
| Gabinete | Diseño en FreeCAD de dos piezas, 130 × 120 × 48 mm, para impresión 3D |

# Estado del arte

El registro del ECG en la industria se divide en cuatro familias de equipos:

- **Electrocardiógrafos de 12 derivaciones** para diagnóstico en consultorio: 10 electrodos, 10 s de registro, ADC de 24 bits, banda 0,05 – 150 Hz [12].
- **Monitores de cabecera multiparamétricos**: 3 a 12 derivaciones continuas, SpO₂, presión, alarmas (norma IEC 60601-2-27) [13].
- **Holter y registradores ambulatorios**: 24 h a 14 días en memoria con análisis posterior (IEC 60601-2-47).
- **Dispositivos personales**: registradores de mano, accesorios para teléfono y relojes con ECG de 30 s de una derivación.

Los front-ends integrados (AD8232 de una derivación [4], familia ADS129x de 8 canales con ADC de 24 bits) concentran amplificación, filtrado, RLD y detección de electrodo suelto en un chip. En software, Pan y Tompkins (1985) [1] sigue siendo la referencia para detectar el QRS en tiempo real, mejorado por las reglas de Hamilton y Tompkins (1986) [2] y por los índices de calidad de señal [3] que usan los equipos portátiles para no informar valores falsos. Este proyecto se ubica entre el monitor continuo y el registrador: muestra en forma continua, graba toda la sesión y la envía a una PC. La comparación con productos comerciales está en la sección {sec:costos}.

# Principio de funcionamiento

## Hardware

!fig hw | figs/sistema_bloques.png | Diagrama en bloques del hardware. | 16.5

!figs montajes | figs/prototipo_modulos_cableados.jpg ; figs/equipo_shield_superior.jpg | Módulos interconectados con cables (izquierda) y montaje sobre el shield (derecha). | 16.5

El equipo existe en dos montajes con el mismo firmware: los módulos interconectados por cables y los mismos módulos sobre el shield de interconexión ({fig:montajes}). Los electrodos captan la diferencia de potencial entre LA y RA (≈ 1 mV). El AD8232 la amplifica ≈ 1100 veces, elimina la continua de los electrodos y el ruido por encima de 40 Hz, y la centra en 1,65 V. El STM32F446RE la digitaliza a 2 kHz con disparo por timer y DMA, la procesa y distribuye los resultados a la pantalla, la microSD, la PC y el puerto serie del ST-LINK. El teclado maneja el menú.

## Software

!fig sw | figs/software_arq.png | Arquitectura del software (Escrutar – Procesar – Activar). | 16.5

El firmware sigue el esquema Escrutar – Procesar – Activar sobre FreeRTOS [9], con los filtros de la biblioteca CMSIS-DSP [10]. La interrupción del DMA notifica a la tarea DSP (prioridad máxima), que procesa bloques de 100 ms y los reparte por StreamBuffers a las tareas de pantalla, USB y microSD, de menor prioridad. Así ninguna salida lenta puede atrasar la adquisición.

!fig dsp | figs/dsp_cadena.png | Cadena de procesamiento digital. | 16.5

# Dispositivos y periféricos empleados

!tab dispositivos | Módulos y componentes. | 2.2,4.4
| Dispositivo | Características relevantes |
| NUCLEO-F446RE (MB1136) [5] | STM32F446RET6 Cortex-M4F, 512 KB Flash, 128 KB RAM; ST-LINK/V2-1 con puerto serie virtual y MCO de 8 MHz; regulador 3,3 V de 500 mA |
| Módulo AD8232 (tipo SparkFun SEN-12650) [4] | Amplificador de instrumentación G = 100, pasa-altos 0,5 Hz, segunda etapa G ≈ 11 con pasa-bajos 40 Hz, RLD, LO±, SDN; conector de 3,5 mm |
| Shield TFT 2,4" ILI9341 + microSD [6] | 240 × 320, RGB565, bus paralelo de 8 bits; lector microSD en SPI |
| Teclado de membrana 1×4 | 4 teclas a un común; conector de 5 pines |
| Cable de 3 derivaciones y electrodos Ag/AgCl | Rojo RA, amarillo LA, verde RL; electrodos descartables con gel |
| Tarjeta microSD | FAT32, hasta 32 GB por partición |
| Shield de interconexión (propio) | PCB de una cara, 100 × 100 mm: zócalo del AD8232, conectores de paso para el shield TFT y ficha USB hacia PA11/PA12 |
| USB de datos | Cable cortado a CN10 (versión cableada) o ficha USB hembra del shield; solo D+, D− y GND |

!tab periferic | Periféricos del STM32 utilizados. | 1.6,2.4,2.6
| Periférico | Configuración | Uso |
| RCC + PLL | HSE bypass 8 MHz → 84 MHz CPU, 48 MHz USB (respaldo HSI) | Reloj del sistema |
| TIM3 | 84 MHz / 8400 / 5 = 2 kHz, TRGO | Disparo del ADC |
| ADC1 canal 10 | 12 bits, 480 ciclos de muestreo, disparo externo | Señal del AD8232 |
| DMA2 Stream0 | Circular, 16 bits, interrupción de media y fin | Doble buffer de 400 muestras |
| GPIO | Bus LCD (11 salidas), LO± (entradas pull-down), SDN, teclas (pull-up), CS SD | Control y estado |
| SPI1 | Maestro, modo 0, 328 kHz / 10,5 MHz | microSD |
| USART2 | 921600 baudios 8N1 | ECG al Serial Plotter por el ST-LINK |
| USB OTG FS | Device, clase Custom HID | Comunicación con la PC |
| DWT | Contador de ciclos | Medición del costo del DSP |
| TIM4 | Base de tiempo de la HAL | (SysTick reservado a FreeRTOS) |

# Esquemáticos

## Conexionado

!fig esquema | figs/esquema_conexionado.png | Esquema de conexionado entre los módulos. | 16.5

!tab pines | Asignación de pines. | 1.9,2.6,1.9,3
| Señal | Pin | Periférico | Función |
| AD8232 OUTPUT | PC0 (A5) | ADC1_IN10 | Señal de ECG amplificada |
| AD8232 LO+ / LO− | PC10 / PC11 | GPIO entrada, pull-down | Alto = electrodo LA / RA desconectado |
| AD8232 SDN | PC12 | GPIO salida | Bajo = módulo apagado |
| LCD D0 … D7 | PA9, PC7, PA10, PB3, PB5, PB4, PB10, PA8 | GPIO salida | Bus de datos de 8 bits |
| LCD RD / WR / RS / CS / RST | PA0 / PA1 / PA4 / PB0 / PC1 | GPIO salida | Control del bus 8080 |
| SD SCK / MISO / MOSI / CS | PA5 / PA6 / PA7 / PB6 | SPI1 (AF5) + GPIO | microSD |
| Teclas 1 / 2 / 3 / 4 | PB15 / PB14 / PB2 / PB1 | GPIO entrada, pull-up | Teclado (común a GND) |
| USB D− / D+ | PA11 / PA12 | USB OTG FS | PC |
| USART2 TX / RX | PA2 / PA3 | USART2 | ST-LINK VCP |
| SWDIO / SWCLK | PA13 / PA14 | SWD | Programación |

## Etapa analógica

!fig ad | figs/ad8232_cadena.png | Cadena analógica del AD8232. | 16

!fig elec | figs/electrodos_esquema.png | Electrodos y entradas del AD8232. | 12

El esquemático completo de cada módulo es el publicado por su fabricante: NUCLEO-F446RE (ST, MB1136), módulo AD8232 (SparkFun SEN-12650, hardware abierto) y el shield TFT (genérico, controlador ILI9341). El shield de interconexión solo une pines: sus únicos componentes son la ficha USB y dos capacitores de filtro.

## Shield de interconexión

!fig shieldsch | figs/shield_esquematico.png | Esquemático del shield de interconexión (KiCad). | 16.5

# PCBs

Además de las PCB de los módulos comerciales (Nucleo-64 MB1136 de 4 capas, módulo AD8232 de 2 capas y shield TFT), el equipo tiene un **shield de interconexión propio** que reemplaza el cableado de la primera versión. Se diseñó en KiCad y se fabricó en forma artesanal en una placa de fenólico de una cara.

- **Formato:** 100 × 100 mm, una sola capa de cobre (cara inferior). El cobre libre forma un plano de masa.
- **Ubicación:** entre la Nucleo (abajo) y el shield TFT (arriba), con conectores de paso en CN5, CN6, CN8 y CN9. CN7 y J8 se sueldan directamente sobre los pines macho de los conectores morpho de la Nucleo.
- **Pistas:** 1,5 mm para la alimentación (3V3 y E5V), 0,8 mm para D+ y D− y 0,7 mm para el resto; la salida analógica del AD8232 llega a A5 (PC0) por una pista propia.
- **Conectores propios:** J5 para el módulo AD8232, CN7 (2×3) para LO+, LO−, SDN y E5V, J8 (1×2) para D+ y D− en CN10-12 y CN10-14, y J7 para la ficha USB, con C1 (100 nF) y C2 (10 µF) entre VBUS y masa.

!figs shield | figs/shield_layout.png ; figs/shield_3d_cara_cobre.png | Shield de interconexión: pistas y conectores vistos desde arriba, a partir del archivo de KiCad (izquierda), y vista 3D de la cara de cobre con el plano de masa (derecha). | 16

!figs shieldfoto | figs/equipo_shield_superior.jpg ; figs/equipo_shield_inferior.jpg | Shield armado: vista superior con la pantalla y el AD8232 (izquierda) y vista inferior con la Nucleo enchufada (derecha). | 16

**Errores de la versión 1 y correcciones.**

- La huella de la ficha USB tipo B tenía los pines intercambiados de a pares: VBUS quedaba en D− (4,8 V medidos en PA11) y GND en D+, y la PC no detectaba el equipo. Se reemplazó por una ficha USB hembra cableada solo a D+, D− y GND.
- J8 quedó corrido un paso (2,54 mm) respecto de CN10-12/14 y hubo que forzarlo; algunas soldaduras quedaron frías y se rehicieron.
- VBUS de la ficha estaba unido a E5V con dos capacitores de filtro. Esa entrada no sirve sin cambiar el puente JP5 y el ST-LINK igual debe quedar conectado por el reloj; en la versión actual VBUS no se conecta.

**Propuesta para la versión 2.** Corregir la huella USB (o usar una de biblioteca verificada) y la posición de J8; rutear D+ y D− como par con protección ESD (por ejemplo USBLC6-2); agregar un conector para el teclado (orden COM-3-4-1-2), puntos de prueba para 3,3 V, OUTPUT, LO± y SDN, y máscara antisoldante.

# Tipos de comunicación empleadas

!tab comunic | Comunicaciones del equipo. | 1.6,1.3,1.6,3.1
| Enlace | Tipo | Velocidad | Detalle |
| STM32 ↔ microSD | SPI (serie síncrona, intraplaca) | 328 kHz al iniciar, 10,5 MHz después | Modo 0, CS por software; comandos SD en modo SPI (CMD0, 8, 55/41, 58, 16, 17, 24) [7]; FatFs [8] |
| STM32 → pantalla | Paralelo 8 bits tipo Intel 8080 | ≈ 2 a 4 MB/s (limitado por software) | Escrituras por BSRR con tablas precalculadas; WR ≥ 24 ns |
| STM32 ↔ PC | USB 2.0 Full Speed, HID | 12 Mbit/s (se usan ≈ 1,7 KB/s) | Reportes de 64 bytes, hasta uno por milisegundo [11]; adentro viaja texto con líneas I, E, B y P |
| STM32 → ST-LINK | UART (USART2) | 921600 baudios | ECG en texto para el Serial Plotter |
| ADC → memoria | DMA | 2000 muestras/s | Circular, doble buffer, sin CPU |
| Entre tareas | Notificaciones, StreamBuffers, cola | — | Ver la sección {sec:rtos} |

En cada reporte HID el byte 0 indica cuántos bytes de texto son válidos (1 a 62), el byte 1 es el número de reporte (0 a 255, cíclico) y los bytes 2 a 63 llevan el texto. Si falta un número, la PC descarta la línea cortada. El dispositivo se identifica con VID 0483, PID 5750 y el nombre «ECG TD2 UTN FRBA».

!tab proto | Protocolo USB (texto ASCII, una línea por mensaje). | 0.6,3,3.4
| Tipo | Formato | Contenido |
| I | I,ECG_TD2,ver,250,1365 | Identificación, frecuencia de muestreo y counts por mV (cada 2 s) |
| E | E,base,s0,…,s24 | Índice absoluto de la primera muestra y 25 muestras |
| B | B,r_abs | Latido válido: índice absoluto de la onda R |
| P | P,bpm,rr,qrs,r×100,var,reg,sqi,cc,lead,meas,pausa,rec,alarma,iir | Parámetros y estado |

# Consumos eléctricos y dimensionamiento

!tab consumos | Consumo estimado a partir de las hojas de datos. | 2.6,1.2,1.2,2.6
| Bloque | Tensión | Corriente | Comentario |
| STM32F446RE a 84 MHz con periféricos | 3,3 V | 20 – 40 mA | Con ART y periféricos activos |
| ST-LINK/V2-1 y LEDs | 5 V / 3,3 V | 30 – 50 mA | Siempre activo |
| Pantalla TFT (retroiluminación) | 3,3 – 5 V | 50 – 80 mA | Mayor consumo |
| microSD | 3,3 V | 1 – 100 mA | Picos al escribir |
| AD8232 | 3,3 V | ≈ 0,17 mA | < 1 µA con SDN = 0 |
| **Total** | **5 V** | **≈ 150 – 250 mA** | **≈ 0,75 – 1,25 W** |

**Dimensionamiento de la alimentación.** Un puerto USB 2.0 entrega 500 mA: el margen es de al menos 2 veces. El regulador de 3,3 V de la Nucleo (500 mA) alimenta todo lo que no es la retroiluminación ni el ST-LINK: con ≈ 150 mA en 3,3 V disipa (5 − 3,3) V × 0,15 A ≈ 0,26 W, sin necesidad de disipador. Con un power bank de 10 000 mAh (≈ 37 Wh) el equipo funcionaría del orden de 30 horas.

# Cálculos

## Reloj y timer

!eq f_PLL = 8 MHz / M(8) × N(336) = 336 MHz

!eq f_CPU = 336 MHz / P(4) = 84 MHz ;   f_USB = 336 MHz / Q(7) = 48 MHz

!eq f_ADC,trigger = 84 MHz / (PSC + 1) / (ARR + 1) = 84 MHz / 8400 / 5 = 2000 Hz

## Conversión analógica-digital

- Resolución del ADC [15]: 3,3 V / 4096 = 0,806 mV por count. Referida a la piel (÷ 1100): **0,73 µV por count**.
- Constante de amplitud: 1 mV × 1100 = 1,1 V → 1,1 × 4096 / 3,3 ≈ **1365 counts/mV**.
- Rango útil: ± 1,65 V / 1100 ≈ **± 1,5 mV** respecto del centro; la onda R medida (1,3 – 1,8 mV) queda dentro.
- Tiempo de conversión: (480 + 12) ciclos / 21 MHz = **23,4 µs**, muy por debajo del período de 500 µs. El tiempo de muestreo largo permite cargar el capacitor del ADC aunque la salida del AD8232 tenga impedancia de algunos kΩ.
- Promedio de 8: reduce el ruido aleatorio en √8 ≈ 2,8 veces (≈ 1,5 bits efectivos) y tiene ceros en los múltiplos de 250 Hz (anti-alias antes de decimar).

## Presupuesto de tiempo real

!tab presupuesto | Presupuesto de CPU por bloque de 100 ms. | 3,1.6,2
| Concepto | Valor | Comentario |
| Ciclos disponibles por bloque | 8 400 000 | 100 ms × 84 MHz |
| FIR de 83 coeficientes × 25 muestras | ≈ 2 075 MAC | Más 4 biquads: ≈ 125 MAC |
| Peor caso medido de la tarea DSP | 135 612 ciclos | 1,6 ms (incluye detector e interrupciones) |
| Uso de CPU de la tarea DSP | 1,6 % | Margen > 60 veces |
| Plazo para procesar una mitad del DMA | 100 ms | Antes de que el DMA la vuelva a escribir |

## Ancho de banda de las salidas

- **USB:** cada bloque (línea E de 25 muestras, P y B ocasional) ocupa de 2 a 4 reportes de 64 bytes. Medido: 26,5 reportes/s → **≈ 1,7 KB/s**, menos del 3 % de los 1000 reportes/s que admite el enlace.
- **UART:** 25 muestras × ≈ 6 caracteres = 150 bytes por bloque → 1,5 KB/s; a 921600 baudios (92 KB/s) ocupa ≈ 1,6 ms por bloque.
- **microSD:** 250 filas/s × ≈ 27 bytes ≈ **6,8 KB/s ≈ 25 MB por hora**: una tarjeta de 32 GB guarda más de 1000 horas.
- **Pantalla:** un latido son 240 columnas × 148 píxeles × 2 bytes ≈ 71 KB por segundo, más el panel cuando cambia.

## Memoria

!tab memoria | Uso de memoria del firmware. | 2.2,1.4,1.6,3.4
| Recurso | Usado | Disponible | Detalle |
| Flash | 113 KB | 512 KB (22 %) | HAL, FreeRTOS, FatFs, CMSIS-DSP, USB, fuente |
| RAM estática | 54 KB | 128 KB (42 %) | Incluye el heap de FreeRTOS (32 KB); quedan 18 KB libres en el heap |
| Pilas de tareas | 12 KB | heap de 32 KB | DSP 2 KB, teclado 0,5 KB, pantalla 4 KB, USB 1,5 KB, registro 4 KB |

## Cálculos térmicos y mecánicos

- **Térmico:** la potencia total (≈ 1 W) se reparte entre varios integrados; el que más disipa es el regulador de 3,3 V (≈ 0,26 W en un encapsulado DFN con plano de cobre). No se requieren disipadores ni ventilación; en las pruebas de más de 5 minutos no se observó calentamiento apreciable.
- **Mecánico:** en la versión cableada el conjunto Nucleo + shield TFT mide ≈ 70 × 82 × 35 mm y el AD8232 y el teclado quedan sueltos. Sobre el shield de interconexión todo queda en una placa de 100 × 100 mm. El gabinete diseñado ({fig:gabinete}) tiene dos piezas atornilladas en las esquinas: una base de 130 × 120 mm con tres columnas de 12 mm para la Nucleo y dos guías, y una carcasa de 130 × 120 × 45 mm con ventana biselada de 60 × 43 mm para la pantalla, rebaje de 71 × 22 × 1,2 mm para el teclado (con ranura para su cable), abertura de 30 × 15 mm para la ficha USB y un orificio de 5 mm frente al conector de electrodos. Se exportó a STL para impresión 3D. Falta una abertura para el mini-USB del ST-LINK, necesario para alimentar el equipo.

!fig gabinete | figs/gabinete.png | Gabinete diseñado en FreeCAD. | 12.5

# Firmware

## Tareas de FreeRTOS {#rtos}

!tab tareas | Tareas de la aplicación. | 1.9,1.1,0.8,2.2,2.6
| Tarea | Prioridad | Pila | Se despierta | Hace |
| DSP | 40 | 2 KB | Notificación del DMA cada 100 ms | Decimación, filtros, detector, reparto |
| Teclado | 32 | 0,5 KB | Cada 10 ms | Antirrebote y eventos |
| Pantalla (defaultTask) | 24 | 4 KB | Bloque o 40 ms | Menú, latido cada 1 s, panel |
| USB | 20 | 1,5 KB | Bloque | Protocolo de texto |
| Registro SD | 16 | 4 KB | Bloque | CSV en la microSD |

!fig tiempos | figs/tiempos_100ms.png | Uso del tiempo en un período de 100 ms (esquemático). | 16

## Porciones de código trascendentes

El código sigue las reglas principales de BARR-C:2018 [14] y está documentado con Doxygen; el detalle función por función está en el Anexo de código.

**Interrupción del DMA.** Solo notifica a la tarea DSP; cada mitad del buffer tiene su bit.

!src isr | Core/Src/ad8232.c | HAL_ADC_ConvHalfCpltCallback | Interrupción de media transferencia (ad8232.c).

**Decimación y filtrado.** Promedio de 8 en enteros, precarga del pasa-altos y filtros CMSIS-DSP.

!src filt | Core/Src/ecg_dsp.c | L207-L246 | Núcleo del procesamiento de un bloque (ecg_dsp.c).

**Detector.** Derivada, cuadrado, ventana de 150 ms y RMS, muestra por muestra.

!src qrs | Core/Src/ecg_qrs.c | L398-L417 | Etapas de Pan-Tompkins (ecg_qrs.c).

**Publicación sin mutex.** Posición de la R, barrera de memoria y contador.

!src pub | Core/Src/ecg_qrs.c | L348-L361 | Publicación de resultados (ecg_qrs.c).

**Bus rápido de la pantalla.** Un byte = 3 escrituras a BSRR y el pulso de WR.

!cod lcd | Escritura de un byte en el bus 8080 (ili9341.c).
```
static void LCD_Write8(uint8_t data)
{
    GPIOA->BSRR = lcd_bsrr_a[data];     /* bits del byte que están en el puerto A */
    GPIOB->BSRR = lcd_bsrr_b[data];     /* ... en el puerto B */
    GPIOC->BSRR = lcd_bsrr_c[data];     /* ... en el puerto C */
    LCD_WR_GPIO_Port->BSRR = (uint32_t)LCD_WR_Pin << 16;   /* WR = 0 (>= 24 ns) */
    LCD_WR_GPIO_Port->BSRR = (uint32_t)LCD_WR_Pin;         /* flanco de subida: captura */
}
```

**Antirrebote del teclado.**

!src keys | Core/Src/ecg_keys.c | L86-L124 | Tarea del teclado (ecg_keys.c).

**Envío en reportes HID con doble buffer.**

!src usb | Core/Src/ecg_usb.c | L154-L186 | Reparto del texto en reportes HID (ecg_usb.c).

**Respaldo del reloj.**

!src clk | Core/Src/ecg_clock.c | ECG_Clock_HandleError | Paso del HSE al HSI (ecg_clock.c).

# Cronograma

!fig gantt | figs/gantt.png | Cronograma real del proyecto. | 16

# Costos {#costos}

!tab bom | Costo de materiales del prototipo (precios de referencia en USD, diciembre de 2026). | 3,0.6,1.2,2.4
| Componente | Cant. | USD | Fuente / comentario |
| NUCLEO-F446RE | 1 | 14,85 | DigiKey |
| Kit AD8232 con cable y electrodos | 1 | 20,00 | SparkFun USD 24,41; kits genéricos 17–25 |
| Shield TFT 2,4" ILI9341 + microSD | 1 | 12,75 | BuyDisplay |
| Teclado de membrana 1×4 | 1 | 2,95 | Adafruit 1332 |
| Electrodos 3M Red Dot 2560 (50) | 1 | 16,49 | Walmart |
| Tarjeta microSD 32 GB | 1 | 10,00 | Estimado |
| Cables, cinta | — | 5,00 | Estimado |
| Shield: placa, percloruro, pines, ficha USB | — | 5,00 | Estimado |
| Gel y alcohol | — | 6,00 | Estimado |
| **Total** |  | **93,04** | ≈ ARS 154 000 al dólar oficial (≈ 1655 ARS/USD) |

!fig costos | figs/costos.png | Distribución del costo de materiales. | 12.5

!fig mercado | figs/mercado.png | Comparación con productos comerciales (precios de referencia). | 12.5

Una versión producto con placa propia costaría del orden de USD 45 por unidad en una serie de 100 (estimación), sin certificación. Como dispositivo médico requeriría registro ante la ANMAT y ensayos IEC 60601; el nicho realista es el educativo. El análisis completo está en el Informe final.

# Desafíos y soluciones

!tab probs | Principales problemas y su solución. | 2.4,2.8,2.8
| Problema | Causa | Solución |
| Se perdía la mitad de las muestras | Se procesaba una sola mitad si llegaban las dos notificaciones juntas | Procesar ambas mitades y contar el evento |
| Cuelgues al mostrar números | sprintf con %f desbordaba la pila | Más pila, control de desborde, texto sin printf |
| LEAD OFF aleatorio | LO± flotantes | Pull-down internos |
| Conflicto en PA5 (LED y SCK) | Pin compartido | ADC movido a PC0 |
| La placa no arrancaba con HSE | MCO del ST-LINK ausente en una placa | Respaldo automático a HSI |
| USB no enumeraba con HSI | El USB exige 48 MHz ± 0,25 % | HSE del ST-LINK con PLL Q = 7 |
| Código borrado al regenerar | Fuera de USER CODE | Módulos propios y bloques USER CODE |
| FC de 120 lpm falsa | Se contaban ondas T | Seguir el pico, umbral en amplitud, regla de onda T |
| FC falsa sin ECG | No se evaluaba la calidad | Índice de calidad (Orphanidou) |
| «Basura» en pantalla | Tarea de pantalla lenta (HAL por bit) | Tablas BSRR, panel con caché, detección de huecos |
| FatFs no reconocía la SD | Plantilla de user_diskio | USER_status con el estado real |
| SD de 64 GB sin FAT32 | Límite de Windows | Partición de 32 GB con diskpart |
| Transitorio al reconectar | Escalón en el pasa-altos | Precarga del estado |
| Datos corruptos por USB | La función de envío USB no copia | Doble buffer |
| Teclas cambiadas | Orden real de las pistas 3-4-1-2 | Mapeo verificado con multímetro |
| Ruido con electrodos «bien pegados» | Electrodos reutilizados | Electrodos nuevos, piel limpia, cables sujetos |
| La PC no detectaba el USB del shield | Huella USB con pines cruzados; J8 corrido un paso | Ficha USB hembra cableada a D+, D− y GND |

# Conclusiones

El sistema cumple los requisitos de la materia y del anteproyecto, con las modificaciones justificadas en el Informe final (pantalla paralela, 84 MHz, 250 Hz efectivos, USB HID en lugar de CDC). Funciona igual con los módulos cableados y sobre el shield propio, y el gabinete quedó diseñado para imprimir. El uso de CPU (1,6 %) y de memoria (22 % de Flash, 42 % de RAM) deja margen amplio para crecer. Las mejoras prioritarias son la segunda versión del shield (huella USB corregida y protección ESD), el aislamiento del USB, la alimentación a batería y un reloj de tiempo real para fechar los registros.

#* Bibliografía

[1] J. Pan and W. J. Tompkins, "A Real-Time QRS Detection Algorithm," *IEEE Trans. Biomed. Eng.*, vol. BME-32, no. 3, pp. 230–236, 1985.

[2] P. S. Hamilton and W. J. Tompkins, "Quantitative Investigation of QRS Detection Rules Using the MIT/BIH Arrhythmia Database," *IEEE Trans. Biomed. Eng.*, vol. BME-33, no. 12, pp. 1157–1165, 1986.

[3] C. Orphanidou et al., "Signal-Quality Indices for the Electrocardiogram and Photoplethysmogram," *IEEE J. Biomed. Health Inform.*, vol. 19, no. 3, pp. 832–838, 2015.

[4] Analog Devices, "AD8232 — Single-Lead, Heart Rate Monitor Front End," hoja de datos.

[5] STMicroelectronics, "RM0390 Reference manual: STM32F446xx," "DS10693 STM32F446xC/E" y "UM1724 STM32 Nucleo-64 boards."

[6] Ilitek, "ILI9341 a-Si TFT LCD Single Chip Driver," hoja de datos V1.11.

[7] SD Association, "SD Specifications Part 1: Physical Layer Simplified Specification."

[8] ChaN, "FatFs — Generic FAT Filesystem Module."

[9] R. Barry, *Mastering the FreeRTOS Real Time Kernel*; FreeRTOS, documentación de notificaciones y stream buffers.

[10] Arm Ltd., "CMSIS-DSP Software Library."

[11] USB Implementers Forum, "Device Class Definition for Human Interface Devices (HID) 1.11."

[12] J. G. Webster (Ed.), *Medical Instrumentation: Application and Design*, 4th ed. Wiley, 2010.

[13] IEC 60601-1 e IEC 60601-2-27: equipos electromédicos — seguridad general y monitores de ECG.

[14] M. Barr, *Embedded C Coding Standard (BARR-C:2018)*.

[15] Cátedra de Técnicas Digitales II, UTN FRBA, apuntes de DSP en Cortex-M, ADC/DAC e interfaz analógica-digital.
