!caratula
!indice 2

# Introducción

Este anexo acompaña al informe final y describe el código fuente del proyecto: para cada módulo se indica **qué hace**, su **interfaz pública**, las **funciones principales** con su código y una explicación breve de cómo funcionan. Se transcriben las funciones que forman el núcleo del sistema; el resto (código generado por CubeMX, bibliotecas de ST, FreeRTOS, FatFs y CMSIS-DSP) se menciona pero no se reproduce.

## Estructura del proyecto

!tab arbol | Carpetas del proyecto de STM32CubeIDE (C_FreeRTOS_Digital_ECG_Monitor_DSP). | 2.4,4.2
| Carpeta / archivo | Contenido |
| Core/Inc/ecg_config.h | Parámetros comunes: frecuencias, tamaños de bloque, prioridades, pilas y el mensaje entre tareas |
| Core/Src/ad8232.c | Adquisición: ADC + DMA + TIM3, leads-off, apagado |
| Core/Src/ecg_dsp.c | Tarea DSP: decimación, filtros, reparto del bloque |
| Core/Src/ecg_qrs.c | Detector de QRS, mediciones e índice de calidad (sin HAL) |
| Core/Src/ecg_display.c, ili9341.c, font5x7.c | Tarea de pantalla, driver del ILI9341 y fuente de 5 × 7 |
| Core/Src/ecg_keys.c, ecg_menu.c | Tarea del teclado y máquina de estados del menú |
| Core/Src/ecg_logger.c, sd_spi.c | Registro en la microSD y driver SPI de la tarjeta |
| Core/Src/ecg_usb.c | Tarea USB y protocolo de texto |
| Core/Src/ecg_clock.c | Respaldo del reloj HSE → HSI |
| Core/Src/main.c | Generado por CubeMX; el código propio está en los bloques USER CODE |
| FATFS/Target/user_diskio.c | Enlace entre FatFs y el driver sd_spi.c |
| USB_DEVICE/App/usbd_desc.c, usbd_custom_hid_if.c | Descriptores USB (nombre del producto) y descriptor de reporte HID |
| Drivers/, Middlewares/ | HAL de ST, CMSIS, CMSIS-DSP, FreeRTOS, FatFs y pila USB (no se modifican) |
| docs/interfaz_usb/ecg_monitor_usb.py | Interfaz gráfica de PC (Python) |
| docs/analisis_python/ | Scripts de análisis y validación del detector en PC |

## Convenciones

- Cada módulo tiene un `.c` y un `.h`; las funciones públicas llevan el prefijo del módulo (`ECG_DSP_`, `AD8232_`, …) y las privadas son `static`.
- Tipos de ancho fijo (`uint8_t`, `int16_t`, `float32_t`), constantes con sufijo `u`, llaves en todos los bloques y sin memoria dinámica fuera de FreeRTOS, siguiendo BARR-C:2018.
- Documentación en formato Doxygen (`@brief`, `@param`, `@return`) en los encabezados.
- Las variables que comparten varias tareas son `volatile` y de 8, 16 o 32 bits (acceso atómico en el Cortex-M4).
- Todo el código agregado a archivos de CubeMX está dentro de los bloques `USER CODE BEGIN … END`.

# Configuración común (ecg_config.h)

Define los parámetros que comparten todos los módulos. Cambiar la frecuencia de muestreo, el tamaño de bloque o una prioridad se hace solo aquí.

!src cfg | Core/Inc/ecg_config.h | L28-L108 | Parámetros comunes del firmware (ecg_config.h).

- **ECG_ADC_FS_HZ / ECG_OSR / ECG_FS_HZ:** el ADC muestrea a 2 kHz y se promedian 8 muestras: el procesamiento trabaja a 250 Hz.
- **ECG_BLOCK_LEN:** 25 muestras útiles = 100 ms. Es el período de toda la cadena y el tamaño de cada mensaje entre tareas.
- **ECG_COUNTS_PER_MV:** calibración de amplitud (1365 counts del ADC por mV en la piel).
- **ecg_msg_t:** el mensaje que viaja de la tarea DSP a la pantalla y al USB. Lleva el índice absoluto de la primera muestra para ubicar la onda R y detectar bloques perdidos.

# Programa principal (main.c)

`main.c` lo genera CubeMX. El código propio está en los bloques USER CODE y se limita a llamar a los módulos en el orden correcto.

!src mainini | Core/Src/main.c | L130-L141 | Configuración del reloj con respaldo (USER CODE Init y SysInit).

!src main2 | Core/Src/main.c | L151-L156 | Inicialización del AD8232 y de la pantalla antes de FreeRTOS (USER CODE 2).

!src mainrtos | Core/Src/main.c | L174-L194 | Creación de buffers y tareas (USER CODE RTOS_QUEUES y RTOS_THREADS).

!src maindef | Core/Src/main.c | L558-L566 | La defaultTask inicia el USB y ejecuta la tarea de pantalla.

!src mainerr | Core/Src/main.c | Error_Handler | Error_Handler: si falla el HSE durante la configuración del reloj, se pasa al HSI.

**Orden de arranque.** La pantalla y el AD8232 se inicializan antes de `osKernelInitialize()` porque usan `HAL_Delay` y, una vez llamada una función de FreeRTOS, las interrupciones quedan enmascaradas hasta que arranca el planificador. Los StreamBuffers se crean antes que las tareas que los usan. `MX_USB_DEVICE_Init()` se llama dentro de la defaultTask (lo ubica así CubeMX con FreeRTOS).

# Reloj (ecg_clock.c)

**Qué hace:** permite que el equipo arranque aunque el reloj externo HSE (8 MHz que entrega el ST-LINK por MCO) no esté disponible.

!tab apiclk | Interfaz de ecg_clock.h. | 2.6,4
| Función / variable | Descripción |
| ECG_Clock_BeginConfig() | Marca que empieza SystemClock_Config() |
| ECG_Clock_EndConfig() | Marca el fin y registra en clk_hse_ok la fuente real del PLL (bit PLLSRC) |
| ECG_Clock_HandleError() | Llamada desde Error_Handler: si se estaba configurando el reloj, apaga el HSE y arma el PLL desde el HSI. Devuelve 1 si se recuperó |
| clk_hse_ok | 1 = HSE (exacto, apto para USB); 0 = HSI (respaldo). Se muestra en DIAGNÓSTICO |

!src clk | Core/Src/ecg_clock.c | ECG_Clock_HandleError | Paso del HSE al HSI dentro de Error_Handler (ecg_clock.c).

**Cómo funciona:** si `HAL_RCC_OscConfig` falla con el HSE, la HAL llama a `Error_Handler`. Como la bandera `s_in_config` indica que se estaba configurando el reloj, se arma el mismo árbol desde el HSI (16 MHz / 16 × 336 / 4 = 84 MHz y / 7 = 48 MHz) y se retorna: `SystemClock_Config` continúa con `HAL_RCC_ClockConfig` y el sistema queda a 84 MHz. Con HSI el USB puede no enumerar (el HSI tiene ± 1 % de error), pero el resto del equipo funciona.

# Adquisición (ad8232.c)

**Qué hace:** arranca el muestreo por hardware (TIM3 → ADC1 → DMA2) y avisa a la tarea DSP cada vez que se completa media vuelta del buffer; además lee los pines de electrodo suelto y maneja el apagado del módulo.

!tab apiad | Interfaz de ad8232.h. | 2.8,3.8
| Función | Descripción |
| AD8232_Init(hadc, htim) | Guarda los handles del ADC y del timer y enciende el AD8232 (SDN = 1) |
| AD8232_Start(task) | Registra la tarea a notificar y arranca el ADC con DMA circular y el TIM3 |
| AD8232_GetHalf(half) | Puntero a la mitad 0 o 1 del buffer (200 muestras crudas) |
| AD8232_LeadsOff() | 1 si LO+ o LO− están en alto (electrodo suelto) |
| AD8232_SetShutdown(off) | 1 = apaga el módulo (SDN = 0, < 1 µA) |

!src adstart | Core/Src/ad8232.c | AD8232_Start | Arranque del muestreo (ad8232.c).

!src adlo | Core/Src/ad8232.c | AD8232_LeadsOff | Lectura directa de LO+ y LO− (ad8232.c).

!src adhalf | Core/Src/ad8232.c | HAL_ADC_ConvHalfCpltCallback | Interrupción de media transferencia (ad8232.c).

!src adfull | Core/Src/ad8232.c | HAL_ADC_ConvCpltCallback | Interrupción de transferencia completa (ad8232.c).

**Puntos clave:**

- La tarea se registra **antes** de arrancar el DMA, para que la primera interrupción ya tenga a quién avisar.
- Las interrupciones solo hacen `xTaskNotifyFromISR` con un bit por mitad (`eSetBits`) y `portYIELD_FROM_ISR`: si la tarea DSP es la de mayor prioridad lista, corre apenas termina la interrupción.
- LO± se leen del registro `IDR` (una sola lectura de 32 bits) y SDN se escribe con `BSRR` (atómico), sin llamadas a la HAL.

# Procesamiento digital (ecg_dsp.c)

**Qué hace:** es la tarea de tiempo real. Cada 100 ms toma un bloque de 200 muestras crudas, lo decima a 25 muestras, lo filtra, ejecuta el detector y reparte el bloque a la pantalla, al USB, a la microSD y al puerto serie del ST-LINK.

!tab apidsp | Interfaz de ecg_dsp.h. | 2.6,4
| Función / variable | Descripción |
| ECG_DSP_Start(huart) | Crea la tarea DSP (prioridad 40, pila 2 KB); huart = UART para el Serial Plotter |
| ecg_abs_base | Índice absoluto de la próxima muestra (crece 25 por bloque) |
| ecg_lead_status | 1 = electrodo suelto en el último bloque |
| ecg_adc_sat | 1 = más de la mitad del bloque en un riel del ADC |
| dsp_overrun_count | Veces que llegaron las dos mitades juntas (tarea atrasada) |
| dsp_cycles_last / dsp_cycles_max | Ciclos de CPU del último bloque y del peor caso |

## Coeficientes de los filtros

!src coefs | Core/Src/ecg_dsp.c | L59-L109 | Coeficientes de los filtros en formato CMSIS {b0, b1, b2, −a1, −a2} (ecg_dsp.c).

Los coeficientes se calcularon en Python: el FIR con `scipy.signal.firwin` (ventana de Hamming) y los biquads con las fórmulas estándar de Butterworth, notch y pasa-banda de 2.º orden; luego se verificaron simulando la cadena completa. El FIR es simétrico, por eso el orden invertido que pide `arm_fir_f32` coincide con el original.

## Reinicio de filtros

!src reset | Core/Src/ecg_dsp.c | ECG_DSP_ResetFilters | Borrado de estados de filtros y detector (ecg_dsp.c).

Se llama con el electrodo suelto, con la medición apagada y al cambiar de filtro desde el menú. Pone `hp_prime = 1` para que el próximo bloque precargue el pasa-altos.

## Procesamiento de un bloque

!src proc | Core/Src/ecg_dsp.c | ECG_DSP_ProcessBlock | Procesamiento completo de un bloque (ecg_dsp.c).

Pasos:

1. Lee la configuración del menú (medición encendida, filtro). Si cambió el filtro, reinicia.
2. Si la medición está apagada o hay un electrodo suelto, reinicia los filtros y envía un bloque de ceros.
3. **Decimación:** suma 8 muestras crudas en un entero, cuenta las que tocan los rieles, divide por 8 y resta 2048.
4. **Pre-carga** del pasa-altos si corresponde: d2 = b2·x0, d1 = b1·x0 + d2.
5. Pasa-altos (DF2T en el lugar) y pasa-bajos: FIR o notch + Butterworth según el menú.
6. Pasa-banda 5–15 Hz y detector (`ECG_QRS_Process`).
7. Conversión a `int16_t` con redondeo y `__SSAT`, y medición de ciclos con `DWT->CYCCNT`.
8. Reparto del bloque: pantalla y USB siempre (para que se vea LEAD OFF o APAGADO); microSD solo si se está midiendo; UART para el Serial Plotter.

## Tarea DSP y salida por UART

!src dsptask | Core/Src/ecg_dsp.c | ECG_DSP_Task | Cuerpo de la tarea DSP (ecg_dsp.c).

!src plot | Core/Src/ecg_dsp.c | ECG_DSP_PlotUart | Envío del ECG al Serial Plotter por USART2 (ecg_dsp.c).

La tarea inicializa las estructuras de CMSIS-DSP, habilita el contador de ciclos del núcleo y arranca la adquisición. Luego duerme en `xTaskNotifyWait` hasta cada notificación del DMA. `ECG_DSP_PlotUart` convierte los números a texto sin `printf` (más rápido y con menos pila) y usa un tiempo máximo de 50 ms para que un UART trabado no frene la cadena.

# Detector de QRS y calidad de señal (ecg_qrs.c)

**Qué hace:** recibe muestra por muestra la señal pasa-banda (para detectar) y el ECG filtrado (para medir), detecta los latidos con Pan-Tompkins + Hamilton-Tompkins, mide cada latido, evalúa la calidad de la señal y publica los resultados. No usa la HAL: el mismo archivo se compila en la PC para validarlo.

!tab apiqrs | Interfaz de ecg_qrs.h. | 2.6,4
| Función / variable | Descripción |
| ECG_QRS_Reset() | Vuelve al estado inicial (re-aprende 2 s) |
| ECG_QRS_Process(det, ecg, len, abs_base, sat) | Procesa len muestras nuevas |
| ecg_bpm, ecg_rr_ms, ecg_qrs_ms, ecg_r_mv | FC [lpm] (0 = sin dato), R-R [ms], QRS [ms], onda R [mV] |
| ecg_rr_var_pct, ecg_regular | Variabilidad R-R [%] y 1 = ritmo regular |
| ecg_sqi_ok, ecg_sqi_cc | 1 = señal confiable; correlación con la plantilla × 100 |
| ecg_beat_count | Latidos aceptados desde el arranque |
| ecg_beat_r_abs, ecg_beat_seq | Índice absoluto de la última R válida y contador (se publican con barrera) |

## Constantes del detector

!src qrsk | Core/Src/ecg_qrs.c | L47-L83 | Constantes del detector (ecg_qrs.c).

## Función principal

!src qrsp | Core/Src/ecg_qrs.c | ECG_QRS_Process | Detector muestra por muestra (ecg_qrs.c).

Para cada muestra: guarda el ECG en la historia de 2 s, calcula la derivada de 5 puntos, la eleva al cuadrado (escalada a entero), actualiza la suma corrida de 150 ms y toma la raíz (RMS de la pendiente). Durante 2 s solo mide el máximo. Después calcula el umbral con las medianas de picos de QRS y de ruido. Un candidato empieza cuando el integrador supera el umbral fuera del período refractario y se decide al bajar del umbral: se descarta si hay saturación, si es un artefacto (> 2,5 × QRS) o si es una onda T; si no, se acepta. Si pasa 1,5 R-R sin latido, la búsqueda hacia atrás acepta el mayor pico mayor que la mitad del umbral.

## Funciones auxiliares

!src qmed | Core/Src/ecg_qrs.c | QRS_Median | Mediana por inserción de hasta 8 valores (ecg_qrs.c).

!src qloc | Core/Src/ecg_qrs.c | QRS_LocateR | Ubicación de la onda R en la historia (ecg_qrs.c).

!src qtpl | Core/Src/ecg_qrs.c | QRS_Template | Plantilla y correlación para el índice de calidad (ecg_qrs.c).

!src qwid | Core/Src/ecg_qrs.c | QRS_Width | Duración del QRS por tramos isoeléctricos (ecg_qrs.c).

!src qacc | Core/Src/ecg_qrs.c | QRS_Accept | Latido aceptado: R-R, índice de calidad y publicación (ecg_qrs.c).

- **QRS_Median:** ordena por inserción una copia (máximo 8 elementos): más simple y rápido que un algoritmo general.
- **QRS_LocateR:** el pico del integrador llega 15 a 45 muestras después de la R; busca el máximo absoluto del ECG en ese rango.
- **QRS_Template:** guarda el QRS de −100 a +60 ms sin su valor medio, promedia los últimos 5 y calcula la correlación media de cada uno con el promedio. Con latidos iguales da ≈ 1; con ruido, mucho menos.
- **QRS_Width:** busca a cada lado de la R el primer tramo de 3 muestras con pendiente menor al 15 % de la máxima; acepta anchos de 40 a 160 ms y los promedia.
- **QRS_Accept:** actualiza los niveles y los R-R, calcula el índice de calidad y, si es bueno, publica FC, R-R, variabilidad y onda R. Escribe la posición de la R, ejecuta la barrera `QRS_BARRIER()` (`__DMB`) y recién entonces incrementa `ecg_beat_seq`.

# Pantalla (ecg_display.c e ili9341.c)

**Qué hace:** la tarea de pantalla (la defaultTask) recibe los bloques, guarda 2 s en un anillo, atiende el teclado y el menú, dibuja un latido por segundo y actualiza el panel.

!tab apidisp | Interfaz de ecg_display.h. | 2.6,4
| Función / variable | Descripción |
| ECG_Display_Init() | Inicializa el ILI9341 y dibuja la parte fija (antes del planificador) |
| ECG_Display_CreateQueue() | Crea el StreamBuffer DSP → pantalla (8 mensajes) |
| ECG_Display_Push(msg) | Llamada por la tarea DSP; no bloquea: si no hay lugar, descarta el mensaje entero |
| ECG_Display_Task(arg) | Cuerpo de la tarea (no retorna) |
| disp_gap_count | Huecos detectados en la secuencia de bloques (debe ser 0) |

## Tarea de pantalla

!src disptask | Core/Src/ecg_display.c | ECG_Display_Task | Ciclo de la tarea de pantalla (ecg_display.c).

El ciclo tiene cuatro partes: (1) recibe un bloque con espera máxima de 40 ms, rellena huecos y copia al anillo; si el detector publicó un latido nuevo, lo marca pendiente hasta que llegue su onda T; (2) entrega los eventos de teclado al menú; (3) si cambió la vista del menú, redibuja la barra de teclas y la lista, o vuelve al trazo; (4) cada 250 muestras dibuja el último latido completo (o la señal libre) y actualiza el panel.

## Dibujo del trazo

!src render | Core/Src/ecg_display.c | ECG_Display_Render | Escalado, ganancia automática y dibujo por columnas (ecg_display.c).

Busca el mínimo y el máximo de la ventana para centrar el trazo, elige la ganancia (fija del menú o automática con los últimos 4 latidos) y dibuja columna por columna con `ILI9341_DrawGraphColumn`, que pinta en una sola ventana de escritura el fondo, la grilla de papel y el segmento de señal entre el punto anterior y el actual.

## Panel de parámetros

!src panel | Core/Src/ecg_display.c | ECG_Display_UpdatePanel | Encabezado y panel con caché de lo dibujado (ecg_display.c).

## Driver ILI9341

El driver (2546 líneas, escrito por M. Montenegro y documentado con Doxygen) ofrece inicialización, rotación, primitivas (píxel, líneas, rectángulos, círculos, triángulos), texto con la fuente 5 × 7 en varios tamaños, valores numéricos con unidad, barras de progreso y funciones de gráfico. Para este proyecto se agregaron el bus rápido con tablas BSRR y la columna de gráfico con papel de ECG.

!src lcdtab | Core/Src/ili9341.c | LCD_BuildBusTables | Construcción de las tablas BSRR del bus de 8 bits (ili9341.c).

!src lcdcol | Core/Src/ili9341.c | ILI9341_DrawGraphColumn | Columna del gráfico con grilla de papel de ECG (ili9341.c).

# Teclado (ecg_keys.c)

**Qué hace:** lee las 4 teclas cada 10 ms, elimina rebotes y genera eventos de pulsación y de repetición en una cola.

!tab apikey | Interfaz de ecg_keys.h. | 2.6,4
| Función / macro | Descripción |
| ECG_Keys_Start() | Configura PB15, PB14, PB2 y PB1 con pull-up, crea la cola (8 eventos) y la tarea (prioridad 32) |
| ECG_Keys_Get(&ev) | Saca un evento sin esperar; devuelve 0 si no hay |
| KEY_EV_PRESS / KEY_EV_REPEAT | Tipo de evento (bits altos); KEY_EV_KEY(ev) da la tecla 1–4 |
| keys_state | Estado estable de las teclas (bit k = tecla k+1 apretada) |

!src keyraw | Core/Src/ecg_keys.c | ECG_Keys_ReadRaw | Lectura de las 4 teclas en un byte (ecg_keys.c).

!src keytask | Core/Src/ecg_keys.c | ECG_Keys_Task | Antirrebote y repetición (ecg_keys.c).

!src keystart | Core/Src/ecg_keys.c | ECG_Keys_Start | Configuración de pines, cola y tarea (ecg_keys.c).

Las teclas son activas en bajo (el común va a GND), por eso `ECG_Keys_ReadRaw` invierte la lectura. Un cambio se acepta después de 3 lecturas iguales y distintas del estado estable. Mantener SUBIR o BAJAR genera un evento de repetición a los 600 ms y luego cada 150 ms.

# Menú (ecg_menu.c)

**Qué hace:** implementa la máquina de estados del menú, guarda la configuración (medición, pausa, ganancia, filtro, grabación, alarmas) y arma la «vista» que dibuja la pantalla. No dibuja nada: así la lógica es independiente del display.

!tab apimenu | Interfaz de ecg_menu.h. | 2.6,4
| Función | Descripción |
| ECG_Menu_HandleKey(ev) | Procesa un evento del teclado (transición de estado) |
| ECG_Menu_Tick1s() | Refresca las pantallas con datos en vivo (detenida, grabación, diagnóstico) |
| ECG_Menu_View() | Vista actual: pantalla, título, renglones, selección y teclas soft; version cambia en cada modificación |
| ECG_Menu_Measuring(), Paused(), GainFixed(), FilterIir(), Recording(), MarkCount() | Configuración vigente que leen las otras tareas |
| ECG_Menu_Alarm() | 0 = sin alarma, 1 = FC baja, 2 = FC alta (solo con señal confiable y midiendo) |

!src mkey | Core/Src/ecg_menu.c | ECG_Menu_HandleKey | Transiciones según la tecla (ecg_menu.c).

!src mok | Core/Src/ecg_menu.c | ok_pressed | Acción de la tecla OK en cada submenú (ecg_menu.c).

!src madj | Core/Src/ecg_menu.c | adjust | Ajuste de los límites de alarma con sus restricciones (ecg_menu.c).

!src mmeas | Core/Src/ecg_menu.c | set_measuring | Encendido y apagado de la medición (ecg_menu.c).

!src malarm | Core/Src/ecg_menu.c | ECG_Menu_Alarm | Evaluación de la alarma de FC (ecg_menu.c).

`build_view()` (no transcripta) arma los renglones de cada pantalla con funciones propias de texto (`kv`, `kvn`, `u2s`) en lugar de `sprintf`. El menú lo ejecuta solo la tarea de pantalla; las demás tareas leen la configuración con las funciones `ECG_Menu_…`, que devuelven variables de 8 o 32 bits (lectura atómica).

# Registro en la microSD (ecg_logger.c, sd_spi.c, user_diskio.c)

## Tarea de registro

!tab apilog | Interfaz de ecg_logger.h. | 2.6,4
| Función / variable | Descripción |
| ECG_Logger_CreateQueue() / ECG_Logger_Start() | StreamBuffer de 4 bloques y tarea (prioridad 16, pila 4 KB) |
| ECG_Logger_Push(block) | Llamada por la tarea DSP; no bloquea |
| sd_logging_ok, sd_fresult, sd_write_errors | Estado: grabando, último código de FatFs, errores de escritura |
| sd_file_num, sd_rec_samples, sd_events | Número del archivo actual, muestras grabadas y eventos marcados |

!src lopen | Core/Src/ecg_logger.c | ECG_Logger_OpenNext | Creación del próximo ECG_nnnn.CSV sin pisar archivos (ecg_logger.c).

!src ltask | Core/Src/ecg_logger.c | ECG_Logger_Task | Tarea de registro (ecg_logger.c).

La tarea abre un archivo cuando el menú pide grabar y la medición está encendida, y lo cierra al apagar o al poner GRABAR = NO. Cada bloque se convierte en 25 filas de texto en RAM y se escribe con un solo `f_write`; `f_sync` se llama cada 10 bloques. Ante 5 errores seguidos cierra y desmonta para reintentar.

## Driver de la tarjeta en modo SPI

!tab apisd | Interfaz de sd_spi.h. | 2.6,4
| Función | Descripción |
| SD_Init() | Inicializa la tarjeta (0 = correcto; 1–6 = paso que falló) y detecta SDSC/SDHC |
| SD_ReadBlock(sector, buff) | Lee un sector de 512 bytes (CMD17) |
| SD_WriteBlock(sector, buff) | Escribe un sector de 512 bytes (CMD24) |

!src sdcmd | Core/Src/sd_spi.c | SD_SendCmd | Envío de un comando de 6 bytes y espera de la respuesta R1 (sd_spi.c).

!src sdinit | Core/Src/sd_spi.c | SD_Init | Secuencia de inicialización (sd_spi.c).

!src sdwr | Core/Src/sd_spi.c | SD_WriteBlock | Escritura de un sector (sd_spi.c).

## Enlace con FatFs

!src dread | FATFS/Target/user_diskio.c | USER_read | Lectura de sectores pedida por FatFs (user_diskio.c).

!src dwrite | FATFS/Target/user_diskio.c | USER_write | Escritura de sectores pedida por FatFs (user_diskio.c).

`USER_initialize` llama a `SD_Init`; `USER_status` devuelve el estado real (la plantilla de CubeMX lo reiniciaba); `USER_ioctl` informa sectores de 512 bytes; `CTRL_SYNC` devuelve OK directamente porque `SD_WriteBlock` ya espera a que la tarjeta termine cada escritura.

# Comunicación USB (ecg_usb.c)

**Qué hace:** envía a la PC, por USB HID, las muestras, los latidos y los parámetros en líneas de texto repartidas en reportes de 64 bytes.

!tab apiusb | Interfaz de ecg_usb.h. | 2.6,4
| Función / variable | Descripción |
| ECG_USB_CreateQueue() / ECG_USB_Start() | StreamBuffer de 8 mensajes y tarea (prioridad 20, pila 1,5 KB) |
| ECG_USB_Push(msg) | Llamada por la tarea DSP; no bloquea |
| ECG_USB_Connected() | 1 si la PC configuró el dispositivo (estado CONFIGURED y clase HID activa) |
| usb_tx_blocks, usb_drop_count | Bloques enviados y descartados porque la PC no leía |

!src ufmt | Core/Src/ecg_usb.c | ECG_USB_Format | Armado de las líneas I, E, B y P sin printf (ecg_usb.c).

!src usend | Core/Src/ecg_usb.c | ECG_USB_Send | Reparto del texto en reportes HID con doble buffer (ecg_usb.c).

!src utask | Core/Src/ecg_usb.c | ECG_USB_Task | Tarea USB (ecg_usb.c).

!src uconn | Core/Src/ecg_usb.c | ECG_USB_Connected | Detección de la PC conectada (ecg_usb.c).

Las funciones `put_str`, `put_field` y `put_eol` escriben texto y enteros con signo directamente en el buffer. Como `USBD_CUSTOM_HID_SendReport` envía desde el buffer original sin copiarlo, el reporte siguiente se arma en el otro buffer. El nombre del producto, «ECG TD2 UTN FRBA», y el PID 5750 están en `usbd_desc.c`. En `usbd_custom_hid_if.c` solo se agregó el descriptor de reporte, que le dice a la PC qué tamaño y qué significado tienen los datos.

!src udesc | USB_DEVICE/App/usbd_custom_hid_if.c | L91-L112 | Descriptor de reporte HID (usbd_custom_hid_if.c).

# Interfaz gráfica de PC (ecg_monitor_usb.py)

**Qué hace:** muestra en vivo lo que envía el equipo y permite revisar los registros de la microSD o de la PC. Está escrita en Python 3 con Tkinter, Matplotlib, NumPy e hidapi (archivo `requirements.txt`).

!tab clases | Estructura del programa. | 2,4.6
| Clase / función | Responsabilidad |
| Protocolo | Interpreta las líneas I, E, B y P; guarda los últimos segundos en un arreglo; cuenta líneas con error y bloques perdidos (hueco = NaN) |
| Reportes | Une los reportes HID en líneas completas; si falta un número de reporte, descarta la línea cortada |
| FuenteHID | Hilo que lee los reportes del equipo y pone las líneas en una cola |
| FuenteDemo | Hilo que simula el envío USB a partir de un registro real (modo demo) |
| Registro | Carga un CSV completo (formatos de la microSD actuales y anteriores, y de la PC), calcula ondas R, parámetros por instante, tendencia de FC y el resumen |
| Monitor | Ventana: barra de conexión y de archivo, gráfico de ECG, panel, tendencia; actualiza 10 veces por segundo con tick() |
| equipos_disponibles(), carpeta_sd() | Buscan el equipo HID «ECG TD2» y la unidad con archivos ECG_*.CSV |
| main() | Opciones de línea de comandos: --conectar, --archivo, --desde, --demo, --captura |

!src pyprot | docs/interfaz_usb/ecg_monitor_usb.py | L141-L186 | Interpretación de una línea del protocolo y manejo de bloques perdidos (Protocolo).

!src pyrep | docs/interfaz_usb/ecg_monitor_usb.py | L359-L376 | Unión de los reportes HID en líneas de texto (Reportes).

!src pyser | docs/interfaz_usb/ecg_monitor_usb.py | L387-L405 | Hilo de lectura del equipo (FuenteHID.run).

Los hilos de lectura nunca tocan la ventana: ponen lo recibido en una cola que `Monitor.tick()` vacía desde el hilo de Tkinter, la única forma segura de actualizar una interfaz Tk. El gráfico usa *blitting* de Matplotlib (se redibuja solo la línea y los marcadores sobre un fondo guardado) para sostener 10 cuadros por segundo.

# Scripts de análisis (docs/analisis_python)

!tab scripts | Scripts de análisis y validación. | 2.2,4.4
| Script | Qué hace |
| ecg_comun.py | Lectura de registros, filtros y utilidades comunes |
| detector_ref.py | Modelo en Python del detector (referencia) |
| correr_detector_c.py | Compila ecg_qrs.c en la PC y lo corre sobre un registro (mismo código que el firmware) |
| validacion.py | Señales sintéticas y comparación detector inicial / actual (tablas y figuras de validación) |
| analizar_registro.py | Analiza un ECG_nnnn.CSV: FC de la placa contra la PC, estado de la señal, espectro |
| graficos_ecg.py, graficos_filtros.py | Figuras del informe (ondas del ECG, respuestas de los filtros) |
| generar_todo.py | Ejecuta todo lo anterior y regenera los resultados |
