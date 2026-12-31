!caratula

# Resumen del Informe final {#r-inf}

Este documento resume el Informe final y los manuales de ingeniería, de reparaciones y de usuario. El desarrollo completo, las referencias bibliográficas y el código comentado están en los documentos originales.

## Objetivo y resultado

Se diseñó y construyó un **monitor de electrocardiograma (ECG) digital de una derivación** con la placa NUCLEO-F446RE (STM32F446RE, Cortex-M4F), el front-end analógico AD8232, una pantalla TFT de 2,4" con lector microSD y un teclado de membrana de 4 teclas. Bajo **FreeRTOS**, el equipo filtra la señal con **CMSIS-DSP**, detecta cada latido y calcula la frecuencia cardíaca (FC), el intervalo R-R, la duración del QRS, la amplitud de la onda R y la variabilidad del ritmo. Muestra un latido por segundo en la pantalla, graba la sesión en la microSD y la envía por **USB** a una interfaz gráfica en Python.

Con electrodos nuevos midió FC de 68 a 87 lpm, QRS de 49 a 72 ms y onda R de 1,34 a 1,77 mV, coincidió con una pulsera comercial dentro de pocos latidos por minuto y usó como máximo el 1,6 % de la CPU, sin pérdida de datos.

**Advertencia:** es un prototipo educativo. No es un dispositivo médico, no está aislado eléctricamente de la PC y no debe usarse para diagnosticar.

## Arquitectura del sistema

Los electrodos (RA, LA y RL) llevan la señal al AD8232, que la amplifica unas 1100 veces, la filtra entre 0,5 y 40 Hz y la centra en 1,65 V. El STM32 la digitaliza a 2 kHz, la procesa y reparte el resultado a la pantalla (bus paralelo de 8 bits), la microSD (SPI1), la PC (USB) y el puerto serie del ST-LINK ({fig:hw}). Todo se alimenta con los 5 V del mini-USB del ST-LINK, que además entrega el reloj de 8 MHz del que se obtienen los 48 MHz exactos que necesita el USB.

!fig hw | figs/sistema_bloques.png | Diagrama en bloques del hardware. | 12

El hardware se armó en dos versiones con el mismo firmware ({fig:montajes}): primero los módulos unidos con cables y después sobre un **shield de interconexión** propio, una placa de una cara de 100 × 100 mm diseñada en KiCad y fabricada por el grupo, con el zócalo del AD8232, conectores de paso para la pantalla y una ficha USB de datos. Se diseñó además un **gabinete** de dos piezas en FreeCAD para impresión 3D.

!figs montajes | figs/prototipo_modulos_cableados.jpg ; figs/equipo_shield_superior.jpg | Módulos interconectados con cables (izquierda) y montaje sobre el shield (derecha). | 12.5

La comunicación con la PC usa el USB propio del STM32 (PA11 y PA12), que en la Nucleo no tiene conector: va por un segundo cable, solo con D+, D− y GND. Los 5 V de la PC no se conectan, para no unirlos con los del ST-LINK.

## Software y FreeRTOS

El firmware sigue el esquema **Escrutar – Procesar – Activar**. El TIM3 dispara el ADC cada 0,5 ms y el DMA llena un doble buffer de 400 muestras. Cada mitad (100 ms) despierta por notificación directa a la tarea DSP, la de mayor prioridad, que reparte el bloque procesado por *stream buffers* a las tareas de pantalla, USB y microSD ({tab:tareas}). Si una de esas salidas se demora, se descartan bloques de esa salida y la adquisición no se frena.

!tab tareas | Tareas de la aplicación (prioridad más alta = más importante). | 1.7,1,2.6,3.3
| Tarea | Prioridad | Se despierta | Hace |
| DSP | 40 | Notificación del DMA cada 100 ms | Decimación, filtros, detector y reparto del bloque |
| Teclado | 32 | Cada 10 ms | Antirrebote y eventos de teclas (por una cola) |
| Pantalla | 24 | Llegada de un bloque o 40 ms | Menú, latido cada 1 s y panel de valores |
| USB | 20 | Llegada de un bloque | Protocolo de texto hacia la PC |
| Registro SD | 16 | Llegada de un bloque | Archivo CSV en la microSD |

## Procesamiento de la señal

Cada 8 muestras a 2 kHz se promedian en una (250 Hz): el promedio actúa como anti-alias y reduce √8 veces el ruido del ADC. Los filtros se calculan en punto flotante de 32 bits con CMSIS-DSP ({tab:filtros}). El peor caso medido de la tarea DSP fue de 135 612 ciclos por bloque: 1,6 ms de los 100 ms disponibles.

!tab filtros | Filtros digitales (fs = 250 Hz). | 2,3.2,2.8
| Filtro | Diseño | Para qué |
| Pasa-altos 0,5 Hz | Butterworth de 2.º orden con estado precargado | Deriva de la línea de base, sin transitorio al reconectar |
| Pasa-bajos (por defecto) | FIR de 83 coeficientes, fc = 43 Hz, fase lineal | 50 Hz (−59 dB) y ruido muscular sin deformar el QRS |
| Alternativa del menú | Notch de 50 Hz + Butterworth de 4.º orden | Menor retardo; es la propuesta del anteproyecto |
| Pasa-banda 5–15 Hz | Un biquad | Solo para detectar el QRS |

## Detección de latidos y calidad de señal

El detector combina **Pan-Tompkins** (derivada, cuadrado y ventana móvil de 150 ms) con el umbral adaptativo de **Hamilton-Tompkins**, y agrega período refractario, rechazo de ondas T, búsqueda de latidos perdidos y descarte de artefactos.

El primer registro real mostró que el detector inicial siempre informaba una FC, aunque no hubiera ECG. Por eso se agregó un **índice de calidad de señal (SQI)**: la FC se publica solo si, en los últimos 5 latidos, la frecuencia está entre 40 y 180 lpm, el ritmo es regular, no hay pausas ni saturación y cada latido se parece a la plantilla promedio (correlación mayor que 0,66). Con señal mala la pantalla muestra «---» y RUIDO ({tab:valid}).

!tab valid | Validación en PC con el mismo código C (registro real de 249 s y 8 señales sintéticas). | 2.2,2.8,2.8
| Tramo | Detector inicial | Detector final, con SQI |
| ECG limpio | FC mostrada siempre; 3,2 % errónea | FC mostrada el 82 %; 0 % errónea |
| Sin ECG | FC mostrada siempre; 78,6 % errónea | No muestra FC |
| Artefactos de movimiento | FC mostrada siempre; 54,9 % errónea | FC mostrada el 18 %; 0 % errónea |
| Señales sintéticas | — | FC mostrada el 99,9 %; 0 % errónea |

## Pantalla, teclado, registro y PC

- **Pantalla:** ILI9341 de 240 × 320 por bus paralelo 8080. Una vez por segundo se dibuja el último latido completo, con la onda R siempre en la misma columna, y debajo el panel con los cinco valores y su estado. El driver escribe cada byte con tablas precalculadas para el registro BSRR, lo que eliminó la pérdida de bloques del driver original.
- **Teclado y menú:** 4 teclas con antirrebote, cuya función cambia según la pantalla. El menú tiene ganancia, filtro, grabación con marcas de evento, alarmas de FC y diagnóstico ({fig:pantallas}).
- **microSD:** FatFs sobre un driver SPI propio. Cada sesión crea un archivo ECG_nnnn.CSV con 250 filas por segundo (≈ 25 MB por hora), sincronizado cada segundo.
- **USB y PC:** clase HID, sin drivers ni puerto COM. Cada 100 ms viajan las muestras, los latidos y los parámetros como texto. La interfaz en Python muestra el ECG en vivo, lo graba y abre los registros de la microSD.

!fig pantallas | figs/pantallas_equipo.png | Pantallas del equipo: monitor, medición detenida, menú y submenús. | 9.5

## Resultados

La prueba de referencia se hizo con electrodos nuevos y piel preparada ({tab:medidas}). Una pulsera Huawei Band 6 marcó 81 lpm mientras el monitor mostraba entre 76 y 82 lpm, y la FC recalculada en la PC coincidió con la de la placa en ±2 lpm el 98,8 % del tiempo. No hubo atrasos de la tarea DSP, bloques perdidos ni errores de grabación. Sobre el shield el equipo se comportó igual.

!tab medidas | Mediciones con señal limpia (sesión ECG_0003, 253 s). | 1.6,1.4,2,1.8
| Parámetro | Mediana | Mínimo – máximo | Referencia |
| FC | 76 lpm | 68 – 87 lpm | 60 a 100 lpm |
| R-R | 788 ms | 688 – 888 ms | 600 a 1000 ms |
| QRS | 59 ms | 49 – 72 ms | < 120 ms |
| Onda R | 1,55 mV | 1,34 – 1,77 mV | 0,5 a 2,0 mV |

Casi todo el ruido observado se debió al contacto de los electrodos (reutilizados, piel sin limpiar o cables sueltos); en esos casos el equipo muestra LEAD OFF o RUIDO en lugar de valores falsos.

## Cumplimiento del anteproyecto

Se cumplieron los ítems del anteproyecto con los cambios de la {tab:cumpl}, y se agregaron el índice de calidad, las alarmas, el diagnóstico, el respaldo del reloj y el visor de registros.

!tab cumpl | Diferencias con el anteproyecto. | 2.2,4.8
| Ítem | Cambio y motivo |
| CPU a 180 MHz | 84 MHz: la CPU se usa al 1,6 % y el PLL da a la vez los 48 MHz exactos del USB |
| Muestreo a 500 Hz | 2 kHz con promedio de 8 → 250 Hz: anti-alias y menos ruido |
| Pantalla por SPI con DMA | La pantalla conseguida es paralela; el SPI se usa con la microSD |
| USB CDC (puerto COM) | USB HID a pedido de la cátedra, con el mismo protocolo de texto |
| Notch IIR de 50 Hz | Queda como opción del menú; por defecto se usa un FIR de fase lineal |
| Gabinete | Diseñado en FreeCAD; antes de imprimirlo falta la abertura del mini-USB |

## Costos y mercado

Los materiales del prototipo cuestan unos **USD 93** (≈ ARS 154 000), de los cuales el 24 % son electrodos y gel, que se consumen. Las horas de ingeniería (≈ 400 h, USD 4000) superan más de 40 veces a los materiales. Una versión producto con placa propia costaría unos USD 45 por unidad en una serie de 100, sin certificación. Como dispositivo médico requeriría registro ante la ANMAT y ensayos IEC 60601 y no competiría con registradores certificados de USD 80 a 130: el nicho realista es el educativo.

## Problemas principales

- Muestras perdidas cuando llegaban juntas las dos notificaciones del DMA: se procesan ambas mitades.
- Cuelgues por desborde de pila de `sprintf` con `%f`: más pila, control de desborde y textos sin `printf`.
- USB que no enumeraba: reloj HSE del ST-LINK con respaldo automático al oscilador interno.
- FC falsa por ondas T o ruido: detector Pan-Tompkins + Hamilton-Tompkins e índice de calidad.
- La PC no detectaba el USB del shield (huella con pines cruzados): ficha USB hembra cableada a D+, D− y GND.

## Videos

!tab videos | Videos del proyecto, publicados en YouTube. | 0.5,4.3,1,2.7
| N.º | Video | Duración | Enlace |
| 1 | Equipo, microSD e interfaz de PC | 4:04 | [youtu.be/kh6FAXs7zkY](https://youtu.be/kh6FAXs7zkY) |
| 2 | Recorrido por el teclado y los menús | 11:58 | [youtu.be/25jH-ipq0aA](https://youtu.be/25jH-ipq0aA) |
| 3 | Insumos y preparación | 2:07 | [youtu.be/3hZmCh_mFsk](https://youtu.be/3hZmCh_mFsk) |
| 4 | Colocación de los electrodos | 1:19 | [youtu.be/VBcKKKHl7Q0](https://youtu.be/VBcKKKHl7Q0) |
| 5 | Equipo montado sobre el shield | 0:38 | [youtu.be/kSacya3A-mw](https://youtu.be/kSacya3A-mw) |
| 6 | USB como HID, sin puerto COM | 2:31 | [youtu.be/qqE6gA-ZsUk](https://youtu.be/qqE6gA-ZsUk) |
| 7 | microSD, parte 1: grabación | 2:12 | [youtu.be/vyzX6hb3i48](https://youtu.be/vyzX6hb3i48) |
| 8 | microSD, parte 2: lectura | 2:18 | [youtu.be/9oG5k7-r5pc](https://youtu.be/9oG5k7-r5pc) |

## Conclusiones

El monitor funciona como sistema completo, cableado y sobre el shield propio, y cumple las pautas de la materia. Las lecciones principales: el contacto de los electrodos es lo que más influye en la señal, un detector debe saber cuándo no informar y separar en tareas las salidas lentas protege la adquisición. Como mejoras se proponen un shield versión 2 con la huella USB corregida y protección ESD, aislamiento galvánico con batería y un reloj de tiempo real.

# Resumen del Manual de ingeniería {#r-ing}

## Especificaciones

!tab especif | Especificaciones principales. | 2.2,4.6
| Característica | Valor |
| Derivación | 1 (derivación I: LA − RA); electrodo RL conectado al RLD del AD8232 |
| Front-end | AD8232: ganancia ≈ 1100, banda 0,5 – 40 Hz, detección de electrodo suelto |
| Conversión | ADC de 12 bits a 2 kHz disparado por TIM3, promedio de 8 → 250 muestras/s |
| Procesamiento | Pasa-altos 0,5 Hz; FIR de 83 coeficientes (o notch + IIR); Pan-Tompkins / Hamilton-Tompkins; SQI |
| Pantalla e interfaz | TFT 2,4" ILI9341 (bus 8080); teclado 1×4 con teclas soft y menú |
| Registro | microSD FAT32 por SPI, CSV a 250 Hz, ≈ 25 MB por hora |
| Comunicación con PC | USB 2.0 Full Speed, clase HID, interfaz en Python |
| Alimentación | 5 V por el mini-USB del ST-LINK, ≈ 150 – 250 mA (estimado) |
| Recursos | FreeRTOS con 5 tareas; CPU 1,6 %; Flash 113 KB (22 %); RAM 54 KB (42 %) |
| Montaje | Módulos cableados o shield propio de 100 × 100 mm; gabinete FreeCAD de 130 × 120 × 48 mm |

## Comunicaciones

!tab comunic | Enlaces del equipo. | 1.7,1.9,1.6,2.8
| Enlace | Tipo | Velocidad | Detalle |
| STM32 ↔ microSD | SPI1, serie síncrona intraplaca | 328 kHz al iniciar, luego 10,5 MHz | Comandos SD en modo SPI y FatFs |
| STM32 → pantalla | Paralelo 8 bits (Intel 8080) | ≈ 2 a 4 MB/s | Escrituras BSRR con tablas precalculadas |
| STM32 ↔ PC | USB 2.0 FS, clase HID | 12 Mbit/s (se usan ≈ 1,7 KB/s) | Reportes de 64 bytes con líneas de texto I, E, B y P cada 100 ms |
| STM32 → ST-LINK | USART2 | 921 600 baudios | ECG en texto para el Serial Plotter |
| ADC → memoria | DMA2 circular | 2000 muestras/s | Doble buffer, sin intervención de la CPU |

## Cálculos principales

!eq f_CPU = 8 MHz / 8 × 336 / 4 = 84 MHz ;   f_USB = 8 MHz / 8 × 336 / 7 = 48 MHz

!eq f_muestreo = 84 MHz / 8400 / 5 = 2000 Hz

- **ADC:** 3,3 V / 4096 = 0,806 mV por count, 0,73 µV referidos a la piel. Con ganancia 1100, 1 mV equivale a **1365 counts** y el rango útil es de ±1,5 mV. La conversión tarda 23,4 µs de los 500 µs del período.
- **Tiempo real:** cada bloque dispone de 8,4 millones de ciclos (100 ms a 84 MHz). El FIR suma ≈ 2075 multiplicaciones-acumulaciones por bloque y el peor caso medido de la tarea DSP es de 135 612 ciclos: margen mayor que 60 veces.
- **Salidas:** USB ≈ 1,7 KB/s (menos del 3 % de lo que admite HID); microSD ≈ 6,8 KB/s, 25 MB por hora, más de 1000 horas en 32 GB.
- **Alimentación:** un puerto USB entrega 500 mA, al menos el doble del consumo. El regulador de 3,3 V de la Nucleo disipa ≈ 0,26 W y no necesita disipador. Con un power bank de 10 000 mAh el equipo funcionaría unas 30 horas.

## Shield de interconexión

Placa de una cara de 100 × 100 mm diseñada en KiCad y fabricada sobre fenólico. Se ubica entre la Nucleo y el shield TFT con conectores de paso; las pistas van por la cara inferior (1,5 mm la alimentación, 0,8 mm D+ y D−, 0,7 mm el resto) y el cobre libre forma un plano de masa. Lleva J5 para el AD8232, CN7 para LO+, LO−, SDN y E5V, J8 para D+ y D− (CN10-12 y CN10-14) y la ficha USB, con dos capacitores de filtro.

!figs shield | figs/shield_layout.png ; figs/equipo_shield_inferior.jpg | Shield: pistas y conectores a partir del archivo de KiCad (izquierda) y placa armada vista desde abajo (derecha). | 11

En la versión 1 la huella de la ficha USB tipo B tenía los pines intercambiados de a pares (VBUS llegaba a D−) y J8 quedó corrido un paso respecto de CN10. Se resolvió con una ficha USB hembra cableada solo a D+, D− y GND. La versión 2 debe corregir la huella y la posición de J8, agregar protección ESD en D+ y D−, un conector para el teclado, puntos de prueba y máscara antisoldante.

## Gabinete

Dos piezas atornilladas en las esquinas, exportadas a STL para impresión 3D: una base de 130 × 120 mm con tres columnas para la Nucleo y una carcasa de 45 mm de alto con ventana para la pantalla, rebaje para el teclado, abertura para la ficha USB y un orificio para el cable de electrodos. Falta la abertura del mini-USB del ST-LINK.

# Resumen del Manual de reparaciones {#r-rep}

El equipo está formado por módulos comerciales (NUCLEO-F446RE, AD8232, shield TFT con microSD y teclado 1×4), unidos con cables o sobre el shield de interconexión. Reparar consiste en encontrar el módulo o la conexión con falla y reemplazarlo o rehacerla. Antes de abrir nada conviene reproducir el síntoma y revisar el menú DIAGNÓSTICO: muchas «fallas» son electrodos usados o mal colocados.

## Seguridad

- **Nunca trabaje sobre el equipo con los electrodos colocados en una persona.** El equipo no tiene aislamiento galvánico.
- Alimente solo por USB (5 V). Para probar con una persona use power bank o notebook a batería, sin cargador enchufado a la red.
- No conecte VBUS en el USB de datos ni fuentes externas a VIN o E5V.
- Use pulsera antiestática. Si el consumo supera 400 mA o la placa se calienta, desconecte: hay un cortocircuito.

## Puntos de prueba

!tab tptab | Puntos de prueba principales (equipo midiendo; referencia GND en CN7-20). | 0.6,2.4,2.1,2.4
| TP | Señal | Valor esperable | Si no se cumple |
| TP1 | 5V (CN7-18) | 4,75 – 5,25 V | Cable o puerto USB |
| TP2 | 3V3 (CN7-16) | 3,25 – 3,35 V | Regulador o cortocircuito en 3,3 V |
| TP4 | OUTPUT del AD8232 (PC0) | ≈ 1,65 V en reposo; pulsos de 1–2 V con ECG | Fijo en 0 o 3,3 V: módulo apagado, saturado o dañado |
| TP5 / TP6 | LO+ (PC10) / LO− (PC11) | 0 V con el electrodo conectado; 3,3 V suelto | Revisar electrodo LA / RA y cable |
| TP7 | SDN (PC12) | 3,3 V midiendo; 0 V con la medición apagada | 0 V midiendo: firmware o pin |
| TP8 / TP9 | CS (PB6) / SCK (PA5) de la SD | Pulsos cada ≈ 100 ms; ráfagas de 10,5 MHz | Sin actividad: tarjeta no inicializada o sin archivo |
| TP10 | WR del LCD (PA1) | Ráfagas cada 1 s | Sin ráfagas: firmware detenido |
| TP11 | Teclas PB15 / PB14 / PB2 / PB1 | 3,3 V sueltas; 0 V apretadas | Tecla en corto o pista cortada |
| TP13 | LCD_RST (PC1) | 3,3 V | En 0 V la pantalla queda en blanco |
| TP15 / TP16 | D+ (PA12) / D− (PA11) | ≈ 3,3 V / ≈ 0 V sin cable de datos | D− cerca de 5 V con el cable: ficha cableada al revés |

## Fallas típicas

!tab fallas | Fallas típicas y su solución. | 2.3,2.3,2.4
| Síntoma | Causa probable | Solución |
| Nada enciende | Cable mini-USB o puerto sin alimentación | Cambiar cable o puerto; medir TP1 |
| Pantalla blanca | Shield TFT mal insertado o RST en 0 V | Reinsertar alineado; medir TP13 |
| Pantalla congelada | Firmware detenido (error o desborde de pila) | Reset (B2); regrabar y depurar |
| «Basura» en el trazo | Pin del bus del LCD flojo | Revisar la inserción y los pines D0–D7 |
| LEAD OFF permanente o intermitente | Cable desconectado; electrodo despegado, seco o reutilizado | Conectar el jack de 3,5 mm; electrodos nuevos; medir TP5 y TP6 |
| Trazo plano sin LEAD OFF | AD8232 apagado, sin 3,3 V o dañado | Medir TP4 y TP7; reemplazar el módulo |
| No graba en la microSD | Tarjeta ausente o sin FAT32, o grabación desactivada | Formatear en FAT32; GRABACIÓN SD = SÍ |
| Archivos vacíos o cortados | Tarjeta retirada sin APAGAR | APAGAR y esperar SE PUEDE RETIRAR |
| La PC no reconoce el USB | D+/D− cortados o invertidos, cable de solo carga, reloj interno | Medir TP15 y TP16 y la continuidad hasta CN10-12/14; DIAGNÓSTICO debe decir RELOJ HSE |
| Una tecla no responde | Cable del teclado corrido | Verificar el orden COM-3-4-1-2 en CN10-20 a 28 |

## Procedimientos

- **Prueba rápida:** sin electrodos el encabezado debe decir LEAD OFF y TP5/TP6 estar en 3,3 V. Con electrodos nuevos en un voluntario (equipo a batería), en 5 a 10 s debe aparecer OK con FC entre 50 y 100 lpm.
- **Regrabar el firmware:** abrir el proyecto en STM32CubeIDE, compilar y ejecutar Run. Si se regenera con CubeMX, no editar fuera de los bloques USER CODE.
- **Depurar:** en Live Expressions, `dsp_overrun_count`, `disp_gap_count` y `sd_write_errors` deben quedar en 0, y `clk_hse_ok` en 1.
- **microSD de más de 32 GB:** crear con `diskpart` una partición FAT32 de 32 000 MB.

**Herramientas:** multímetro, osciloscopio de 20 MHz, PC con STM32CubeIDE 1.19 y el proyecto, lector de microSD, electrodos nuevos, soldador de punta fina y pulsera antiestática.

# Resumen del Manual de usuario {#r-usu}

El Monitor de ECG muestra un latido del corazón por segundo y calcula la frecuencia cardíaca y otros valores del latido. Avisa cuando un electrodo se despegó (LEAD OFF) o cuando hay ruido (RUIDO), y en esos casos no muestra valores para no confundir. Graba cada sesión en la microSD y se puede conectar a una computadora. **No es un dispositivo médico:** ante cualquier síntoma, consulte a un médico.

## Seguridad

El equipo no tiene aislamiento eléctrico. Con los electrodos colocados, aliméntelo con un **power bank** o una **notebook a batería**, nunca con un cargador enchufado a la red. No lo use en personas con marcapasos o desfibrilador implantado y retire los electrodos antes de conectar o desconectar cables.

## Preparación y colocación de los electrodos

!figs colocacion | figs/electrodos_esquema.png ; figs/electrodos_foto.png | Posición de los electrodos: esquema (izquierda) y foto real (derecha). | 12

1. Limpie con alcohol las tres zonas y deje secar. Use siempre **electrodos nuevos**.
2. Conecte cada broche a su electrodo antes de pegarlo.
3. **Rojo (RA)** debajo de la clavícula derecha, **amarillo (LA)** debajo de la clavícula izquierda y **verde (RL)** en la parte baja del abdomen, a la izquierda (lados del paciente).
4. Sujete los cables con cinta dejando un bucle, siéntese con la espalda apoyada y quédese quieto y sin hablar.

## Uso del equipo

Al conectar el mini-USB el equipo arranca solo, empieza a medir y graba en la microSD si hay una tarjeta. Los valores aparecen después de 4 o 5 latidos. La función de cada tecla está escrita en la barra inferior de la pantalla ({tab:teclado}); el encabezado indica el estado de la señal ({tab:estados}).

!tab teclado | Función de las teclas. | 2.2,1.5,1.5,1.5,1.5
| Pantalla | Tecla 1 | Tecla 2 | Tecla 3 | Tecla 4 |
| Monitor (midiendo) | APAGAR | PAUSA | PLAY | MENÚ |
| Medición detenida | ENCENDER | — | — | MENÚ |
| Menús | ATRÁS | SUBIR | BAJAR | OK |
| Editando un valor | ATRÁS | +5 | −5 | OK |

!tab estados | Mensajes del encabezado. | 1.6,2.8,2.6
| Mensaje | Qué significa | Qué hacer |
| OK | Señal limpia, valores confiables | Nada |
| RUIDO | Interferencia o movimiento; los valores se ocultan | Quedarse quieto, no hablar, revisar los electrodos |
| LEAD OFF | Electrodo despegado o cable desconectado | Revisar los tres electrodos y el cable |
| APAGADO | Medición detenida | Tecla 1 (ENCENDER) |
| FC BAJA / FC ALTA | La frecuencia salió del rango de la alarma | Avisar; ver ALARMAS FC |

**PAUSA** congela el último latido mientras la medición sigue. **APAGAR** detiene la medición y cierra el archivo: espere SE PUEDE RETIRAR antes de sacar la tarjeta. El menú (tecla 4) tiene GANANCIA (AUTO o fija), FILTRO (FIR o NOTCH + IIR), GRABACIÓN SD (grabar y marcar eventos), ALARMAS FC (mínima y máxima, de 30 a 220 lpm) y DIAGNÓSTICO. La configuración vuelve a los valores de fábrica al desconectar el equipo.

## Uso con la computadora

1. Instale Python 3.10 o posterior y, en la carpeta `interfaz_usb`, ejecute `pip install -r requirements.txt`.
2. Con el equipo encendido, conecte la ficha USB del equipo a la computadora y ejecute `python ecg_monitor_usb.py`.
3. En **Equipo** elija **ECG TD2 UTN FRBA** y pulse **Conectar**. **Grabar CSV** guarda lo recibido; **Abrir archivo SD…** muestra una sesión grabada en la microSD.

## Problemas frecuentes

!tab faq | Problemas frecuentes. | 2.4,4.2
| Problema | Solución |
| La pantalla no enciende | Revise el cable mini-USB y la fuente; pruebe otro cable |
| Siempre LEAD OFF | Revise los 3 electrodos y que el cable esté enchufado al módulo |
| Mucho RUIDO | Electrodos nuevos, piel limpia, cables sujetos, quedarse quieto, computadora a batería |
| El latido aparece invertido | Los electrodos rojo y amarillo están intercambiados |
| No aparece REC | Coloque una microSD en FAT32 y verifique GRABACIÓN SD = SÍ |
| La computadora no encuentra el equipo | Use un cable de datos (no solo de carga) y verifique USB PC en DIAGNÓSTICO |

Los videos de ayuda están en la {tab:videos}. Si el problema continúa, consulte el Manual de reparaciones.
