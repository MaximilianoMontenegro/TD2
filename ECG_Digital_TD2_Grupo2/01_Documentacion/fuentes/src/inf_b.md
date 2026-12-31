# Procesamiento digital: filtros {#filtros}

## La cadena de procesamiento

Cada 100 ms la tarea DSP procesa un bloque siguiendo la cadena de la {fig:dsp}. Hay dos caminos: el **ECG de pantalla**, filtrado para verse bien sin deformarse, y el **camino de detección**, filtrado de forma mucho más agresiva (5 a 15 Hz) solo para encontrar los QRS.

!fig dsp | figs/dsp_cadena.png | Cadena de procesamiento de la tarea DSP: camino de la señal (arriba) y de detección (abajo). | 16.5

## Punto flotante y CMSIS-DSP

Como el Cortex-M4F tiene FPU, los filtros se calculan en punto flotante de 32 bits (`float32_t`), lo que evita los problemas de escalado y desborde del punto fijo vistos en la materia [22], [23]. Se usa la biblioteca **CMSIS-DSP** de ARM [9], optimizada para este núcleo:

- `arm_biquad_cascade_df2T_f32`: filtros IIR como secciones de segundo orden (biquads) en forma directa II transpuesta, que guarda 2 estados por sección y es la recomendada en punto flotante.
- `arm_biquad_cascade_df1_f32`: la misma cascada en forma directa I (usada por la alternativa notch + IIR).
- `arm_fir_f32`: filtro FIR por bloques.

Un biquad calcula y[n] = b0·x[n] + b1·x[n−1] + b2·x[n−2] − a1·y[n−1] − a2·y[n−2]; CMSIS guarda los coeficientes como {b0, b1, b2, −a1, −a2}. Todos se calcularon con Python/SciPy [26] y se verificaron por simulación antes de pasarlos al firmware.

!tab filtros | Filtros de la tarea DSP (fs = 250 Hz). | 1.7,2.6,1.7,3
| Filtro | Diseño | Implementación | Para qué |
| Promedio de 8 | Boxcar a 2 kHz, ceros en múltiplos de 250 Hz | Suma de enteros | Anti-alias y menos ruido del ADC |
| Pasa-altos 0,5 Hz | Butterworth 2.º orden | 1 biquad DF2T, estado precargado | Deriva de línea de base |
| Pasa-bajos FIR (por defecto) | 83 coeficientes, ventana de Hamming, fc = 43 Hz | `arm_fir_f32` | 50 Hz y ruido muscular sin deformar el QRS |
| Notch + IIR (alternativa) | Notch 50 Hz Q = 8 + Butterworth 4.º orden 40 Hz | 3 biquads DF1 | Menor retardo; seleccionable desde el menú |
| Pasa-banda 5–15 Hz | Biquad, f0 = 8,66 Hz, Q = 0,866 | 1 biquad DF2T | Solo para detectar el QRS |

## Pasa-altos de 0,5 Hz

Es un Butterworth de 2.º orden con corte en 0,5 Hz, dentro de lo que pide la norma de monitores cardíacos (corte inferior ≤ 0,67 Hz) [19]. Sus polos quedan muy cerca de z = 1 (0,5 Hz es el 0,2 % de fs), por eso se guardan los coeficientes con toda la precisión de float32 y se usa la forma DF2T, menos sensible al redondeo.

**Pre-carga del estado.** Al encender el equipo o al reconectar un electrodo la entrada pasa de golpe a su valor de continua, y un pasa-altos de 0,5 Hz tarda 1 a 2 s en olvidar ese escalón; el detector lo veía como un artefacto. La solución es cargar los estados con los valores de régimen para esa continua (salida = 0): d2 = b2·x0 y d1 = b1·x0 + d2. Así el filtro arranca estabilizado ({cod:hp}).

!src hp | Core/Src/ecg_dsp.c | L207-L246 | Decimación, pre-carga del pasa-altos y filtros del bloque (ECG_DSP_ProcessBlock).

## Pasa-bajos: FIR de fase lineal o notch + IIR

El filtro por defecto es un **FIR de 83 coeficientes** diseñado por ventanas (Hamming, fc = 43 Hz) [15], [23]. Deja pasar sin cambios hasta 38 Hz (rizado de 0,02 dB) y atenúa más de 51 dB desde 48 Hz (59 dB en 50 Hz). Sus coeficientes son **simétricos** ({fig:fircoef}), lo que garantiza **fase lineal**: todas las frecuencias se retrasan lo mismo, 41 muestras = 164 ms, y el QRS y el segmento ST no se deforman [17].

El anteproyecto proponía un **notch de 50 Hz** más un pasa-bajos IIR. Esa cadena se implementó y se conserva como alternativa: el usuario puede elegirla desde el menú FILTRO sin reprogramar (capítulo {sec:menu}). La {tab:firiir} compara ambas.

!tab firiir | Comparación entre el pasa-bajos FIR y la alternativa notch + IIR. | 2.2,2.6,2.6
| Característica | FIR de 83 coeficientes (por defecto) | Notch + Butterworth IIR (alternativa) |
| Fase | Lineal: no deforma la onda | No lineal: retrasa distinto cada frecuencia |
| Atenuación en 50 Hz | ≈ 59 dB | Muy alta solo en una banda angosta |
| Ruido muscular > 50 Hz | > 51 dB | Cae de a poco (≈ 24 dB por octava) |
| Oscilación después del QRS | No | Sí (el notch de Q alto «suena») |
| Estabilidad | Siempre estable (no tiene polos) | Depende de la precisión de los coeficientes |
| Retardo | 164 ms constantes | Menor, pero variable con la frecuencia |
| Costo por muestra | 83 multiplicaciones-acumulaciones | 15 |

!fig filtresp | v2media/fig_09.png | Respuesta en frecuencia: a) promedio de decimación, b) pasa-altos, c) FIR comparado con la alternativa IIR, d) pasa-banda de detección. | 15.5

!fig fircoef | v2media/fig_10.png | Coeficientes del FIR: la simetría respecto del centro garantiza fase lineal. | 12.5

!fig filtefecto | v2media/fig_11.png | Efecto de los filtros sobre una señal de prueba con 50 Hz, deriva de línea de base y ruido. | 15

## Pasa-banda de 5–15 Hz para la detección

El QRS concentra su energía entre 5 y 15 Hz; las ondas P y T y la deriva están por debajo y el ruido muscular por encima ({fig:filtresp}d). Un biquad pasa-banda aísla esa banda. Esta señal no se muestra: deforma el ECG y solo sirve para detectar.

## Conversión a entero y medición del costo

El ECG filtrado se convierte a enteros de 16 bits con redondeo y saturación usando la instrucción **SSAT** del Cortex-M4: convertir directamente un float fuera de rango a entero es comportamiento indefinido en C. El costo de cada bloque se mide con el contador de ciclos del núcleo (`DWT->CYCCNT`) y queda en `dsp_cycles_last` y `dsp_cycles_max`. El presupuesto es de 8,4 millones de ciclos (100 ms a 84 MHz); el peor caso medido fue de **135 612 ciclos (1,6 ms): el 1,6 % de la CPU**. El menú DIAGNÓSTICO muestra este valor en vivo.

# Detección de latidos y calidad de señal {#detector}

Detectar el QRS parece fácil (es el pico más alto), pero la amplitud cambia con la respiración, la onda T puede ser grande y los artefactos pueden superar al ECG. El detector se basa en dos trabajos clásicos, usados en la mayoría de los monitores: **Pan y Tompkins** (1985) [1] y **Hamilton y Tompkins** (1986) [2], [28]. Procesa una muestra por vez y guarda como máximo 2 s de historia. El archivo `ecg_qrs.c` no usa la HAL, de modo que el mismo código se compiló y se probó en una PC con registros reales.

## Algoritmo de Pan-Tompkins

La {fig:etapas} muestra cada paso sobre el registro real:

1. **Pasa-banda 5–15 Hz** (capítulo anterior).
2. **Derivada de 5 puntos:** realza las pendientes rápidas del QRS.
3. **Cuadrado:** todos los valores quedan positivos y las pendientes grandes se destacan más.
4. **Ventana móvil de 150 ms** (el ancho de un QRS): forma un pulso por latido. Se toma la raíz cuadrada (RMS de la pendiente) para trabajar en amplitud: un latido con la mitad de amplitud vale la mitad y no la cuarta parte, y la respiración ya no hace perder latidos.

!eq d[n] = (2x[n] + x[n−1] − x[n−3] − 2x[n−4]) / 8          integ[n] = √( Σ d²[n−k] / 37 ),  k = 0…36

La suma de la ventana se lleva en **enteros** (se suma el valor que entra y se resta el que sale): en punto flotante esa suma corrida acumularía error de redondeo y derivaría con las horas.

!fig etapas | v2media/fig_12.png | Etapas del detector sobre 5 s del registro real. | 15

!src qrsproc | Core/Src/ecg_qrs.c | L398-L417 | Derivada, cuadrado, ventana móvil y RMS (ECG_QRS_Process).

## Umbral adaptativo de Hamilton-Tompkins

El umbral se ubica entre el nivel de ruido y el nivel de QRS, calculados como la **mediana** de los últimos 8 picos de cada tipo. La mediana, a diferencia del promedio, no se deja arrastrar por un solo valor extremo [2]:

!eq umbral = ruido + 0,3125 · (QRS − ruido)

Durante los primeros 2 s el detector solo mide (aprendizaje). Se agregaron dos protecciones propias: el nivel de ruido se toma de todos los máximos locales que no llegan al umbral, y nunca puede superar la mitad del nivel de QRS.

## Reglas de decisión

Cuando el integrador supera el umbral empieza un candidato; se sigue hasta su máximo y se decide al bajar del umbral ({fig:decision}):

- **Período refractario (200 ms):** después de un latido el corazón no puede volver a latir tan pronto.
- **Onda T:** un candidato a menos de 360 ms del QRS anterior y con menos de la mitad de su pendiente es una onda T; se cuenta como ruido [1].
- **Búsqueda hacia atrás:** si pasan 1,5 R-R sin latido, se acepta el mayor pico de ese intervalo si supera la mitad del umbral (un latido chico que no llegó) [2].
- **Artefacto (propio):** un pico mayor que 2,5 veces la mediana de los QRS se descarta; si aparecen dos seguidos, la amplitud cambió de verdad (se movió un electrodo) y el detector re-aprende.
- **Saturación (propio):** durante 1 s después de que el ADC toca un riel, o el ECG supera ≈ 1,8 mV, no se aceptan latidos.

!fig decision | v2media/fig_13.png | Diagrama de flujo de las reglas de decisión del detector. | 12.5

## Mediciones de cada latido

- **Onda R:** el pico del integrador llega entre 15 y 45 muestras después de la R; se busca el máximo absoluto del ECG de pantalla en ese rango de la historia. Su amplitud / 1365 da los mV.
- **R-R y FC:** se guardan los últimos 5 R-R válidos (entre 200 ms y 3 s) y se usa su mediana.
- **Duración del QRS:** desde la R se avanza hacia cada lado hasta encontrar 3 muestras seguidas con pendiente menor al 15 % de la máxima (tramo isoeléctrico). Se promedia 70 % historia / 30 % nuevo.
- **Variabilidad:** (R-R máximo − R-R mínimo) / R-R medio; más de 20 % se indica IRREG.

## Índice de calidad de señal (SQI) {#sqi}

El análisis del primer registro real mostró el problema principal del detector inicial: **siempre calculaba una FC, aunque no hubiera ECG**; con un electrodo sin contacto el ruido producía «latidos» de hasta 236 lpm. La solución, tomada de Orphanidou y colaboradores [3], es publicar la FC solo si la señal cumple criterios fisiológicos y de forma ({tab:sqi}).

!tab sqi | Criterios del índice de calidad de señal (ventana de 5 latidos). | 1.8,2.6,2.6
| Criterio | Condición para aceptar | Qué detecta |
| Frecuencia fisiológica | 40 ≤ FC ≤ 180 lpm | Ruido que dispara el detector muy seguido o muy poco |
| Regularidad | R-R máximo / R-R mínimo < 2,2 | Latidos falsos intercalados o perdidos |
| Pausa máxima | Ningún R-R ≥ 3 s | Pérdida de señal |
| Forma repetible | Correlación media con la plantilla > 0,66 | «Latidos» que en realidad son ruido |
| Sin saturación | ADC fuera del riel en el último segundo | Artefactos de movimiento grandes |
| Vigencia | Latido válido en los últimos 3 s | Señal que se perdió |

La plantilla es el promedio de los últimos 5 QRS (de 100 ms antes a 60 ms después de la R). Si todos los latidos tienen la misma forma, la correlación de cada uno con la plantilla es cercana a 1; si son ruido, cada «latido» es distinto y la correlación cae ({fig:sqifig}). Con SQI malo la pantalla muestra «---» en todos los valores y RUIDO en el encabezado.

!fig sqifig | v2media/fig_14.png | Plantilla y correlación en un tramo limpio (izquierda) y en un tramo de ruido (derecha) del registro real. | 14

## Publicación de los resultados

Los resultados se guardan en variables globales `volatile` de 8, 16 o 32 bits (`ecg_bpm`, `ecg_rr_ms`, `ecg_qrs_ms`, `ecg_r_mv`, `ecg_sqi_ok`, …), cuya lectura y escritura son atómicas en el Cortex-M4: no hace falta un mutex. La única pareja que debe leerse junta es la posición de la última R y el contador de latidos: el detector escribe primero la posición y después incrementa el contador, con una **barrera de memoria** (`__DMB`) en el medio, y los lectores (pantalla y USB) hacen lo inverso ({cod:accept}).

!src accept | Core/Src/ecg_qrs.c | L348-L361 | Final de QRS_Accept: valores publicados y orden de escritura con barrera.

## Validación

El mismo código C del detector se corrió en una PC sobre el registro de 249 s grabado por el equipo (con tramos limpios, sin contacto y con artefactos, clasificados a mano mirando la señal y el video) y sobre 8 señales sintéticas con latidos conocidos ({fig:valid}, {tab:valid}).

!fig valid | v2media/fig_15.png | Registro real completo y FC mostrada por el detector inicial y por el actual. | 15

!tab valid | Resultados de la validación (FC errónea = fuera de 55–85 lpm con una FC real ≈ 68 lpm). | 2.3,2.6,3
| Tramo del registro | Detector inicial | Detector actual (con SQI) |
| ECG limpio | FC mostrada 100 % del tiempo, 3,2 % errónea | FC mostrada 82 %, 0 % errónea (tarda ≈ 4 latidos en validar) |
| Sin ECG (contacto intermitente) | FC mostrada 100 %, 78,6 % errónea | No muestra FC (0 %) |
| Artefactos de movimiento | FC mostrada 100 %, 54,9 % errónea | FC mostrada 18 %, 0 % errónea |
| 8 señales sintéticas | — | FC mostrada 99,9 %, 0 % errónea |

!tab qrspar | Parámetros del detector y su origen. | 2,2.4,2.4
| Parámetro | Valor | Origen |
| Ventana del integrador | 150 ms (37 muestras) | Pan-Tompkins [1] |
| Período refractario | 200 ms | Pan-Tompkins [1] |
| Ventana de onda T | 360 ms, pendiente < 50 % | Pan-Tompkins [1] |
| Umbral | ruido + 0,3125 (QRS − ruido) | Hamilton-Tompkins [2] |
| Niveles | Mediana de 8 picos | Hamilton-Tompkins [2] |
| Searchback | 1,5 R-R, pico > umbral / 2 | Hamilton-Tompkins [2] |
| Artefacto | > 2,5 × QRS; 2 seguidos re-aprenden | Propio (ajustado con el registro real) |
| Ventana del SQI | 5 latidos (mínimo 4) | Orphanidou [3] (ajustada) |
| Correlación mínima | 0,66 | Orphanidou [3] |
| Aprendizaje inicial | 2 s | Pan-Tompkins [1] |

# Pantalla {#pantalla}

## Controlador ILI9341 y bus paralelo 8080

La pantalla se maneja con un bus de 8 bits y cuatro señales de control: CS (selección), RS (0 = comando, 1 = dato), WR (escritura) y RD (lectura, fija en 1). Para escribir un byte se pone el valor en D0–D7 y se da un pulso bajo en WR: el ILI9341 lo captura en el flanco de subida ({fig:bus8080}). Cada píxel son 2 bytes (RGB565). Para dibujar se define una ventana (comandos 0x2A y 0x2B), se envía 0x2C y luego todos los píxeles seguidos: el controlador avanza solo de columna y de fila [14].

!fig bus8080 | v2media/fig_16.png | Ciclo de escritura del bus 8080: un comando (RS = 0) y después un dato (RS = 1). | 13

## Driver rápido con tablas BSRR

El driver `ili9341.c` fue escrito por un integrante del grupo (M. Montenegro). Su versión original escribía cada bit con `HAL_GPIO_WritePin`: 8 llamadas por byte. Con miles de bytes por segundo la tarea de pantalla no llegaba a tiempo, se perdían bloques y aparecía «basura» en el trazo. La solución fue precalcular, para cada uno de los 256 valores de un byte, qué escribir en el registro **BSRR** de cada puerto (los pines del bus están repartidos entre GPIOA, GPIOB y GPIOC). BSRR pone en 1 y en 0 bits en una sola escritura atómica: un byte son 3 escrituras más el pulso de WR ({cod:lcd}). Las tablas se arman al iniciar a partir de los nombres de pines de CubeMX.

!cod lcd | Escritura de un byte en el bus 8080 con tablas BSRR (ili9341.c).
```
static void LCD_Write8(uint8_t data)
{
    GPIOA->BSRR = lcd_bsrr_a[data];     /* bits del byte que están en el puerto A */
    GPIOB->BSRR = lcd_bsrr_b[data];     /* ... en el puerto B */
    GPIOC->BSRR = lcd_bsrr_c[data];     /* ... en el puerto C */

    /* Pulso de escritura: el ILI9341 toma el dato en el flanco de subida.
       Un store en bajo dura >= 24 ns a 84 MHz (mínimo del ILI9341: 15 ns). */
    LCD_WR_GPIO_Port->BSRR = (uint32_t)LCD_WR_Pin << 16;
    LCD_WR_GPIO_Port->BSRR = (uint32_t)LCD_WR_Pin;
}
```

## Distribución de la pantalla

La pantalla se usa en vertical (240 × 320) y se divide en cuatro zonas ({fig:layout}). De arriba hacia abajo: el **gráfico** de un latido sobre papel de ECG (o la lista del menú); el **panel** con los cinco parámetros, cada uno con su valor, rango normal y estado (NORMAL en verde, ALTO/BAJO en amarillo, «---» sin dato confiable); el **encabezado** con la ganancia, el filtro en uso, USB si hay PC, REC si graba y el estado (OK, RUIDO, LEAD OFF, APAGADO, FC BAJA/ALTA); y abajo de todo la **barra de teclas**, con la función actual de cada una de las 4 teclas.

!figs layout | figs/pantalla_layout.png ; figs/monitor_foto.png | Distribución de la pantalla (izquierda) y pantalla real midiendo (derecha). | 15

## Modo latido

Un monitor clásico dibuja la señal de izquierda a derecha. Con una pantalla de 240 píxeles de ancho eso muestra menos de un latido y el trazo «corre». En su lugar se usa un **modo latido**: una vez por segundo se dibuja el último latido válido completo, siempre con la onda R en la misma columna. Se ven 384 ms antes de la R (onda P) y 576 ms después (onda T), y la imagen queda quieta. La tarea guarda las muestras en un anillo de 512 posiciones (2 s) indexado por el número absoluto de muestra que viaja en cada mensaje; si faltan bloques, el hueco se rellena, se cuenta y no se dibuja ningún latido que lo incluya. Si no hubo latidos válidos en 3 s, se dibuja la señal libre ({fig:dispflujo}).

!fig dispflujo | figs/pantalla_flujo.png | Ciclo de la tarea de pantalla (defaultTask). | 11

## Centrado, ganancia y panel

El trazo se centra con (máximo + mínimo) / 2 de la ventana dibujada. La ganancia AUTO elige entre X0,5 y X8 (X1 = 100 píxeles por mV) según el mayor pico a pico de los últimos 4 latidos: toma la mayor ganancia que ocupe hasta el 80 % de la altura y solo baja si se supera el 95 %, para que no salte con la respiración. Con ruido la ganancia queda congelada (antes subía y amplificaba el ruido). Desde el menú se puede fijar X0,5, X1, X2 o X4. Escribir un carácter grande cuesta varios milisegundos, por eso el panel guarda lo dibujado y solo redibuja los campos que cambiaron.

# Teclado y menú {#menu}

## Lectura del teclado

La tarea KEYS lee las 4 teclas cada **10 ms** con `vTaskDelayUntil` (período exacto). Un cambio se acepta recién cuando se repite en **3 lecturas seguidas** (30 ms): así se filtran los rebotes de la membrana. Si una tecla se mantiene apretada, después de 600 ms genera un evento de repetición cada 150 ms (útil para recorrer listas). Los eventos van por una **cola de FreeRTOS** de 8 lugares a la tarea de pantalla, que es la única que dibuja y por lo tanto la única que maneja el menú: así dos tareas nunca escriben la pantalla a la vez.

!src keys | Core/Src/ecg_keys.c | L86-L124 | Antirrebote y repetición de la tarea del teclado (ECG_Keys_Task).

## Teclas «soft»

El teclado tiene solo 4 teclas, así que su función cambia según la pantalla, como en los monitores comerciales. La función vigente se muestra siempre en la barra inferior de la pantalla, un casillero por tecla en el mismo orden que el teclado ({tab:teclas}).

!tab teclas | Función de las teclas en cada pantalla. | 2.2,1.5,1.5,1.5,1.5
| Pantalla | Tecla 1 | Tecla 2 | Tecla 3 | Tecla 4 |
| Monitor (midiendo) | APAGAR | PAUSA | PLAY | MENÚ |
| Medición detenida | ENCENDER | — | — | MENÚ |
| Menú y listas | ATRÁS | SUBIR | BAJAR | OK |
| Editando un valor | ATRÁS | +5 | −5 | OK |

**APAGAR** detiene la medición, pone el AD8232 en bajo consumo (SDN) y cierra el archivo de la microSD, que se puede retirar. **PAUSA** congela el último latido en la pantalla para observarlo, mientras la medición y la grabación siguen. **PLAY** reanuda el dibujo.

## Máquina de estados del menú

El menú es una máquina de estados ({fig:estados}) implementada en `ecg_menu.c`. Cada tecla produce una transición y luego se arma una «vista» (título, renglones y teclas) que la tarea de pantalla dibuja. El menú no usa `printf`: los textos se arman con funciones propias para no gastar pila.

!fig estados | figs/menu_estados.png | Máquina de estados del menú y teclas en cada estado. | 16

!src menukey | Core/Src/ecg_menu.c | ECG_Menu_HandleKey | Transiciones del menú según la tecla (ecg_menu.c).

## Pantallas del menú

La {fig:pantallas} muestra las pantallas reales del equipo y la {tab:menuop} resume las opciones.

!fig pantallas | figs/pantallas_equipo.png | Pantallas del equipo (cuadros del video de demostración, con la perspectiva corregida). | 16

!tab menuop | Opciones del menú. | 1.7,2.3,3.6
| Submenú | Opciones | Comentario |
| GANANCIA | AUTO, X0,5, X1, X2, X4 | AUTO adapta la escala al latido; las fijas permiten comparar amplitudes |
| FILTRO | FIR FASE LINEAL / NOTCH + IIR | Al cambiar, los filtros se reinician y el detector vuelve a aprender (2 s) |
| GRABACIÓN SD | GRABAR SÍ/NO, MARCAR EVENTO | Muestra archivo, tiempo grabado y eventos. El evento queda marcado en el CSV |
| ALARMAS FC | ACTIVA SÍ/NO, FC MÍNIMA, FC MÁXIMA | Pasos de 5 lpm entre 30 y 220, separación mínima de 10. Fuera de rango: FC BAJA / FC ALTA titilando en el encabezado |
| DIAGNÓSTICO | CPU MÁX., CALIDAD, RELOJ, USB, SD, HEAP, BLOQ. PERDIDOS | Estado interno en vivo, útil para reparar y validar |

La alarma de FC solo se evalúa con señal confiable y midiendo: una FC inventada por ruido nunca dispara la alarma.

# Registro en la microSD {#sd}

## Capas de software

Escribir un archivo en una tarjeta SD involucra varias capas ({fig:sdcapas}). La aplicación usa las funciones de archivo de **FatFs** [12]. FatFs no sabe cómo hablar con el hardware: llama a cinco funciones que CubeMX conecta con `user_diskio.c`, que a su vez usa el driver `sd_spi.c` escrito para este proyecto.

!figs sdcapas | v2media/fig_20.png ; v2media/fig_21.png | Capas de software entre el registro y la tarjeta (izquierda) y secuencia de inicialización en modo SPI (derecha). | 16

## La tarjeta SD en modo SPI

Cada comando son 6 bytes: 0x40 + número, argumento de 32 bits y CRC. La tarjeta responde con un byte R1 (0x00 = correcto, 0x01 = en reposo). La inicialización se hace a 328 kHz (debe ser ≤ 400 kHz) y después se sube a 10,5 MHz [13], [25]. Las tarjetas SDHC/SDXC se direccionan por sector de 512 bytes y las SDSC por byte: el driver lo detecta con el bit CCS del registro OCR. Detalles que evitan errores difíciles de encontrar: durante una lectura se envía 0xFF por MOSI y hay que apagar el SPI antes de cambiar su velocidad. Se corrigió además un error de la plantilla de CubeMX en `user_diskio.c` (`USER_status` reiniciaba el estado y FatFs veía la tarjeta como «no lista»).

## Formato del registro

La tarea de registro crea un archivo nuevo **ECG_nnnn.CSV** cada vez que empieza a grabar, con el primer número libre después del último existente; usa `FA_CREATE_NEW`, que falla si el archivo existe, así nunca se pisa un registro. Se escribe una fila por muestra, 250 por segundo ({tab:csv}). Un minuto ocupa unos 0,4 MB (25 MB por hora).

!tab csv | Columnas del archivo CSV. | 1.4,4,1.6
| Columna | Contenido | Unidad |
| muestra | Número de muestra desde que empezó el archivo (tiempo = muestra / 250) | — |
| ecg | ECG filtrado (el de la pantalla) | counts (÷ 1365 = mV) |
| bpm | Frecuencia cardíaca vigente (0 = sin dato confiable) | lpm |
| rr_ms / qrs_ms | Intervalo R-R (mediana) / duración del QRS | ms |
| r_mv | Amplitud de la onda R | mV |
| sqi | 1 = señal confiable, 0 = ruido o sin señal | — |
| evento | 1 en la fila donde el usuario marcó un evento desde el menú | — |

## Robustez

Las 25 filas de cada bloque se arman en RAM y se escriben con **un solo `f_write`**; cada 10 bloques (≈ 1 s) se llama a `f_sync`, que actualiza el directorio y la FAT: si se corta la energía se pierde como máximo el último segundo. Si la tarjeta se retira, tras 5 errores seguidos la tarea cierra, desmonta y vuelve a intentar cada 2 s, sin afectar al resto del equipo ({fig:logflujo}). Las tarjetas de más de 32 GB deben tener una partición FAT32 (se creó con `diskpart`), porque la biblioteca está configurada sin exFAT para ahorrar memoria.

!fig logflujo | figs/logger_flujo.png | Ciclo de la tarea de registro en la microSD. | 11

# Comunicación USB con la PC {#usb}

## USB HID: reportes de 64 bytes

El STM32F446 tiene un controlador **USB OTG Full Speed** (12 Mbit/s). Se configuró como dispositivo de clase **HID** (*Human Interface Device*), la misma de los teclados y mouses, pero con un formato de datos propio (*Custom HID*). La PC lo reconoce con el driver que ya trae el sistema operativo, no crea un puerto COM y no lo toma como teclado: lo deja libre para la interfaz de PC. Usa el VID 0483 y el PID 5750 de STMicroelectronics y el nombre de producto «ECG TD2 UTN FRBA». CubeMX genera la pila USB (middleware de ST); el código propio está en `ecg_usb.c` y en los bloques USER CODE de `usbd_custom_hid_if.c`.

En HID los datos viajan en **reportes** de tamaño fijo, definidos por un descriptor que la PC lee al conectar el equipo [41]. Se eligieron 64 bytes, el máximo en Full Speed, y la PC consulta al equipo cada 1 ms. El texto a enviar se reparte en reportes numerados ({tab:reporte}).

!tab reporte | Contenido de cada reporte HID. | 1,5.6
| Byte | Contenido |
| 0 | Cantidad de bytes de texto válidos (1 a 62) |
| 1 | Número de reporte, de 0 a 255 y vuelta a empezar. Si falta alguno, la PC descarta la línea cortada |
| 2 a 63 | Texto del protocolo; los bytes que sobran van en cero |

La primera versión usaba la clase CDC (puerto COM virtual). A pedido de la cátedra se pasó a HID; el protocolo de texto quedó igual.

## Protocolo

Cada 100 ms el equipo envía un bloque de líneas de texto ASCII, fácil de leer y de depurar ({tab:proto}). Cada bloque ocupa de 2 a 4 reportes: unos 1,7 KB/s medidos, contra los 64 KB/s que admite el enlace.

!tab proto | Líneas del protocolo USB (una por renglón, terminadas en \n). | 0.6,3,3.4
| Tipo | Formato | Contenido |
| I | I,ECG_TD2,ver,250,1365 | Identificación, frecuencia de muestreo y counts por mV (cada 2 s) |
| E | E,base,s0,s1,…,s24 | Índice absoluto de la primera muestra y las 25 muestras del bloque |
| B | B,r_abs | Nuevo latido válido: índice absoluto de la onda R |
| P | P,bpm,rr,qrs,r×100,var,reg,sqi,cc,lead,meas,pausa,rec,alarma,iir | Parámetros y estado del equipo (los mismos que la pantalla) |

## Tarea USB

La tarea USB (prioridad 20) recibe del DSP el mismo bloque que la pantalla, por su propio StreamBuffer. Si no hay PC conectada, descarta los bloques sin trabajar. Cada reporte espera a que la PC haya leído el anterior. Como la pila USB no copia los datos, se usan **dos buffers alternados**: mientras un reporte se transmite, el siguiente se arma en el otro. Si la PC no lee durante 20 ms, el bloque se descarta y se cuenta, de modo que una PC lenta nunca frena al equipo.

!src usbtask | Core/Src/ecg_usb.c | L154-L186 | Reparto del texto en reportes, con doble buffer y descarte si la PC no lee (ECG_USB_Send).

## Conexión física

D+ y D− llegan a CN10-12 y CN10-14 por un cable cortado (versión cableada) o por la ficha USB del shield (sección {sec:usbpc}). La conexión se detecta por el estado del protocolo (dispositivo configurado por la PC) y el encabezado de la pantalla muestra USB en ese caso.

# Interfaz gráfica de PC {#gui}

## Objetivo y tecnología

La interfaz `ecg_monitor_usb.py` está escrita en **Python 3** con Tkinter (ventana), Matplotlib (gráficos), NumPy e hidapi (lectura del USB). Un solo programa sirve para dos usos:

- **En vivo:** recibe el protocolo USB y muestra los últimos 5 s de ECG sobre papel de ECG, con los latidos marcados y el mismo panel que el equipo. Puede grabar lo recibido en un CSV en la PC.
- **Visor de archivos:** abre los registros de la microSD (`ECG_nnnn.CSV`) o de la PC, con reproducción, saltos de 5 s, velocidad, navegación entre eventos y una tendencia de la FC de todo el registro en la que un clic lleva a ese momento.

Además tiene un modo **demo** que simula el envío USB con un registro real, para mostrar la interfaz sin la placa.

!fig guidemo | figs/gui_vivo.png | Interfaz de PC conectada al equipo por USB HID: ECG en vivo con las ondas R marcadas y panel de parámetros. | 16

!fig guiarch | figs/gui_archivo.png | Visor de registros: la sesión ECG_0003 grabada en la microSD, con controles de reproducción y la tendencia de FC de toda la sesión (la línea blanca es la posición actual). | 16

## Funcionamiento

Un hilo lee los reportes HID, los une y separa las líneas; el hilo de la ventana actualiza el gráfico 10 veces por segundo. Cada línea se valida (tipo, cantidad de campos, índice consecutivo): las líneas con error y los bloques perdidos se cuentan y se muestran abajo a la derecha, y deben quedar en 0. El resumen de un archivo incluye duración, eventos, FC media/mínima/máxima, porcentaje de señal confiable, cantidad de latidos y un índice de ruido. La instalación y el uso paso a paso están en el **Manual de usuario**.

# Sistema operativo de tiempo real {#rtos}

## ¿Por qué un RTOS?

Con un bucle infinito tradicional, dibujar la pantalla o escribir la SD (que pueden tardar decenas de milisegundos) retrasaría el procesamiento de la señal. Un RTOS permite dividir el programa en tareas con prioridades: el planificador siempre ejecuta la tarea lista de mayor prioridad y la interrumpe cuando una más importante tiene trabajo. El proyecto usa **FreeRTOS** a través de la capa CMSIS-RTOS v2 que genera CubeMX [10], [11].

## Tareas y prioridades

!tab tareas | Tareas de la aplicación (prioridades de CMSIS-RTOS v2: más alto = más importante). | 1.9,1.1,0.8,2.2,2.6
| Tarea | Prioridad | Pila | Se despierta | Hace |
| DSP (ecg_dsp.c) | 40 (High) | 2 KB | Notificación del DMA cada 100 ms | Decimación, filtros, detector, reparto del bloque |
| KEYS (ecg_keys.c) | 32 (AboveNormal) | 0,5 KB | Cada 10 ms (vTaskDelayUntil) | Antirrebote y eventos de teclas |
| Pantalla (defaultTask) | 24 (Normal) | 4 KB | Bloque o 40 ms | Menú, anillo, latido cada 1 s, panel |
| USB (ecg_usb.c) | 20 (BelowNormal+4) | 1,5 KB | Llegada de un bloque | Protocolo de texto a la PC |
| LOG (ecg_logger.c) | 16 (BelowNormal) | 4 KB | Llegada de un bloque | CSV en la microSD |
| Timer / Idle | 2 / 0 | — | — | Servicios internos de FreeRTOS |

La **adquisición** tiene la mayor prioridad porque es la única con un plazo estricto: si no procesa un bloque antes de que el DMA vuelva a llenar esa mitad (100 ms), se pierden datos. El **teclado** va segundo: su trabajo es mínimo, pero debe leer cada 10 ms con regularidad. La **pantalla** va en el medio porque es lo que mira el usuario. **USB** y **microSD** van al final: si la PC o la tarjeta se demoran, se llena su buffer y se descartan bloques de esa salida, pero la señal y la pantalla siguen funcionando. La {fig:tiempos} muestra cómo se reparte la CPU en 100 ms.

!fig tiempos | figs/tiempos_100ms.png | Uso del tiempo en un período de 100 ms (esquemático, escala aproximada). | 16

## Comunicación entre tareas

- **Notificación directa (ISR → DSP):** el mecanismo más liviano de FreeRTOS; cada bit indica qué mitad del buffer está lista.
- **StreamBuffer (DSP → pantalla, DSP → USB, DSP → SD):** un buffer por consumidor, con un solo escritor y un solo lector. La tarea DSP nunca espera: si no hay lugar para un mensaje completo, lo descarta entero (un envío parcial dejaba al receptor desfasado).
- **Cola (KEYS → pantalla):** eventos de un byte (tipo y número de tecla).
- **Variables compartidas:** resultados del detector, `volatile` y atómicas, con barrera `__DMB` donde dos valores deben leerse juntos.
- **Semáforo de FatFs:** con `_FS_REENTRANT = 1` FatFs protege sus estructuras internas.

## Interrupciones y FreeRTOS

Solo las interrupciones con prioridad numérica ≥ 5 (`configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`) pueden llamar a FreeRTOS, siempre con funciones `...FromISR`; la del DMA está en 5. La base de tiempo de la HAL usa el TIM4 porque el SysTick lo usa FreeRTOS. Un detalle del arranque: después de la primera llamada a FreeRTOS las interrupciones quedan enmascaradas hasta que arranca el planificador; por eso la pantalla, que usa `HAL_Delay`, se inicializa antes de `osKernelInitialize()`.

## Memoria

!tab memoria | Uso de memoria del firmware final. | 2.2,1.4,1.6,3.4
| Recurso | Usado | Disponible | Detalle |
| Flash | 113 KB | 512 KB (22 %) | HAL, FreeRTOS, FatFs, CMSIS-DSP, pila USB y fuentes |
| RAM estática | 54 KB | 128 KB (42 %) | Incluye el heap de FreeRTOS (32 KB) |
| Heap de FreeRTOS (heap_4) | ≈ 14 KB | 32 KB | Pilas de las tareas, buffers y semáforos; DIAGNÓSTICO muestra 18 KB libres |

`configCHECK_FOR_STACK_OVERFLOW = 2` hace que FreeRTOS verifique en cada cambio de contexto que ninguna tarea haya escrito más allá de su pila; así se detectó que `sprintf` con números de punto flotante necesitaba más pila en la tarea de registro.

## Organización del código

Todo el código propio está en módulos con un archivo `.c` y su `.h`, documentados con Doxygen [21] y escritos siguiendo las reglas principales de BARR-C:2018 [20] (tipos de ancho fijo, constantes con `u`, llaves siempre, `static` para lo privado, sin asignación dinámica fuera del RTOS). Los parámetros comunes están en `ecg_config.h`. La descripción completa de cada módulo y función está en el **Anexo de código**.

!tab modulos | Módulos del firmware. | 1.8,4.6
| Módulo | Responsabilidad |
| ad8232.c / .h | ADC + DMA + TIM3, notificación a la tarea DSP, leads-off y SDN |
| ecg_dsp.c / .h | Tarea DSP: decimación, filtros, salidas y medición de ciclos |
| ecg_qrs.c / .h | Detector de QRS, mediciones del latido e índice de calidad (sin HAL) |
| ecg_display.c / .h | Tarea de pantalla: modo latido, panel, menú en pantalla |
| ili9341.c / .h | Driver de la pantalla (bus 8080, primitivas gráficas, fuente) |
| ecg_keys.c / .h | Tarea del teclado |
| ecg_menu.c / .h | Máquina de estados del menú y configuración |
| ecg_logger.c / .h | Tarea de registro en la microSD |
| sd_spi.c / .h, user_diskio.c | Driver de la SD en modo SPI y enlace con FatFs |
| ecg_usb.c / .h, usbd_custom_hid_if.c | Tarea USB y protocolo |
| ecg_clock.c / .h | Respaldo HSE → HSI del reloj |
| ecg_config.h | Frecuencias, tamaños, prioridades y pilas |
