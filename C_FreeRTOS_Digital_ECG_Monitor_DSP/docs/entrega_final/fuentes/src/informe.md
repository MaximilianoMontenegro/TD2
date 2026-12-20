!caratula
!indice 2

#* Resumen

Este informe describe el diseño, la implementación y las pruebas de un **monitor de electrocardiograma (ECG) digital de una derivación** desarrollado como proyecto integrador de Técnicas Digitales II. El equipo adquiere la señal cardíaca con tres electrodos y el módulo analógico AD8232, la digitaliza con el ADC del microcontrolador STM32F446RE (placa NUCLEO-F446RE) y la procesa en tiempo real bajo **FreeRTOS** con filtros digitales de la biblioteca **CMSIS-DSP**. Un detector de complejos QRS basado en Pan-Tompkins y Hamilton-Tompkins calcula la frecuencia cardíaca (FC), el intervalo R-R, la duración del QRS, la amplitud de la onda R y la variabilidad del ritmo, y un **índice de calidad de señal (SQI)** decide si esos valores son confiables antes de mostrarlos.

La información se presenta en una pantalla TFT de 2,4" (ILI9341) en «modo latido», se maneja con un **teclado de membrana de 4 teclas y un menú** (ganancia, filtro, grabación, alarmas y diagnóstico), se graba en una **tarjeta microSD** (un archivo CSV por sesión) y se envía a una PC por **USB CDC**, donde una **interfaz gráfica en Python** muestra el ECG en vivo y permite revisar los registros de la tarjeta.

En las pruebas con electrodos nuevos el equipo midió FC de 68 a 87 lpm, QRS de 49 a 72 ms y onda R de 1,34 a 1,77 mV, coincidió con una pulsera comercial dentro de pocos latidos por minuto y usó como máximo el 1,6 % de la CPU, sin pérdida de datos. El informe incluye además el cumplimiento del anteproyecto, un análisis de costos y de mercado, los problemas encontrados, los enlaces a los videos demostrativos y, en documentos aparte, el anexo de código y los manuales de ingeniería, de reparaciones y de usuario.

!aviso Este equipo es un prototipo educativo. **No es un dispositivo médico**, no está aislado eléctricamente de la PC y no debe usarse para diagnosticar ni para tomar decisiones sobre la salud de una persona.

# Introducción {#intro}

## Objetivo

Diseñar y construir un electrocardiógrafo digital portátil de una derivación que muestre en tiempo real la señal y los parámetros principales del ritmo cardíaco, cumpliendo las pautas de la materia: sistema multitarea con FreeRTOS y prioridades, acondicionamiento y procesamiento de una variable analógica, al menos una comunicación serie intraplaca, display gráfico, comunicación USB y filtrado digital.

## Alcance

El proyecto abarca la adquisición (AD8232 + ADC + DMA), el procesamiento (filtros y detector de latidos), la presentación (pantalla, teclado y menú), el registro (microSD) y la comunicación con la PC (USB CDC e interfaz gráfica). No incluye una placa base propia ni gabinete, que quedaron como mejoras (capítulo {sec:conclusiones}). El equipo se probó en voluntarios del grupo, en reposo y sentados.

## Organización del informe

Los capítulos 2 a 4 presentan los fundamentos del ECG, el estado del arte y la arquitectura general. Los capítulos 5 a 14 recorren el sistema siguiendo el camino del dato: hardware, adquisición, filtrado, detección, pantalla, teclado y menú, microSD, USB, interfaz de PC y FreeRTOS. Los capítulos 15 y 16 muestran los resultados y cómo se ve y por qué aparece el ruido. Luego se analizan el cumplimiento del anteproyecto, los costos y el mercado, el cronograma, los problemas resueltos y los videos. El código fuente completo, comentado función por función, está en el **Anexo de código**, que se entrega como documento separado.

# Fundamentos del electrocardiograma {#fundamentos}

## El corazón como generador eléctrico

Cada latido comienza con un impulso eléctrico en el nódulo sinusal, el marcapasos natural, que recorre primero las aurículas y luego los ventrículos. Las células del músculo cardíaco se despolarizan (se activan) y después se repolarizan (vuelven al reposo). Estas corrientes llegan a la piel como diferencias de potencial de alrededor de 1 mV, que es lo que mide el ECG ({fig:ecg-ondas}):

- **Onda P:** despolarización de las aurículas (pequeña y redondeada).
- **Complejo QRS:** despolarización de los ventrículos. Es la parte más rápida y de mayor amplitud; la **onda R** es su pico principal y es la que usa el detector para marcar cada latido.
- **Onda T:** repolarización de los ventrículos, más lenta y ancha que el QRS.
- **Intervalo R-R:** tiempo entre dos ondas R consecutivas. La frecuencia cardíaca es FC = 60 / R-R [s].

!fig ecg-ondas | v2media/fig_02.png | Arriba: 4 s del registro real grabado por el equipo en la microSD, con las ondas R detectadas. Abajo: 20 latidos superpuestos y su promedio, con las ondas P, QRS y T. | 15.5

## Derivaciones y colocación de los electrodos {#derivaciones}

Una derivación es la diferencia de potencial entre dos puntos del cuerpo. Einthoven definió tres derivaciones con electrodos en el brazo derecho (RA), el brazo izquierdo (LA) y la pierna izquierda (LL). Este equipo mide la **derivación I = V(LA) − V(RA)**. Como monitor de pecho, los electrodos de medida se colocan **debajo de las clavículas** en lugar de las muñecas, que es equivalente y mucho más estable frente al movimiento de los brazos.

El tercer electrodo, **RL** (*right leg*, «pierna derecha» por su origen en el ECG de extremidades), **no mide**: se conecta a la salida RLD del AD8232, que inyecta en el cuerpo la tensión común de los electrodos de medida invertida y amplificada. Así se reduce la interferencia de 50 Hz que el cuerpo capta como una antena. En este proyecto el electrodo RL se coloca en el **abdomen inferior izquierdo**, lejos del corazón ({fig:electrodos-esq}). La colocación paso a paso, con fotos, está en la sección {sec:electrodos}.

!fig electrodos-esq | figs/electrodos_esquema.png | Colocación de los electrodos y conexión al AD8232. Código de colores del cable: rojo = RA, amarillo = LA, verde = RL. | 13

!nota En el anteproyecto y en este informe el electrodo de referencia se llama **RL**. Algunos comentarios del código y del informe de avance lo llamaban «LL» (pierna izquierda) por la posición física en el abdomen izquierdo; es el mismo electrodo: el verde, conectado a la salida RLD.

## Parámetros medidos y valores de referencia

La pantalla muestra cinco parámetros. Los rangos normales son orientativos para un adulto en reposo [17], [18]; el equipo los usa solo para indicar NORMAL, ALTO o BAJO, nunca para diagnosticar.

!tab param | Parámetros que calcula y muestra el monitor. | 1.2,2.2,3.2,1.8
| Parámetro | Qué es | Cómo se calcula | Referencia |
| FC [lpm] | Frecuencia cardíaca | 60 / mediana de los últimos 5 R-R | 60 a 100 lpm |
| RR [ms] | Tiempo entre latidos | Mediana de los últimos 5 R-R | 600 a 1000 ms |
| QRS [ms] | Duración de la activación ventricular | Del inicio al fin del QRS (tramos isoeléctricos a cada lado de la R) | < 120 ms |
| R [mV] | Amplitud de la onda R | Pico del ECG filtrado / 1365 counts por mV | 0,5 a 2,0 mV (orientativo) |
| VAR [%] | Variabilidad del ritmo | (R-R máx. − R-R mín.) / R-R medio, últimos 5 latidos | < 20 % (criterio propio) |

Una variabilidad de 5 a 15 % en reposo es normal: el ritmo se acelera al inspirar y se frena al espirar (arritmia sinusal respiratoria). Valores mucho mayores indican un ritmo irregular o, más a menudo en este tipo de equipos, un latido perdido o uno falso.

## Ruido e interferencias {#ruido-teoria}

La señal útil mide alrededor de 1 mV y convive con perturbaciones que pueden ser mucho mayores. Conocer su frecuencia es lo que permite elegir los filtros ({tab:perturb}).

!tab perturb | Perturbaciones típicas del ECG y cómo las trata el equipo. | 2,2.4,1.3,2.8
| Perturbación | Origen | Frecuencia | Cómo se combate |
| Deriva de la línea de base | Respiración, movimiento, electrodos | < 0,5 Hz | Pasa-altos de 0,5 Hz |
| Interferencia de red | Acople de la red eléctrica | 50 Hz | RLD (analógico) + pasa-bajos FIR o notch |
| Ruido muscular (EMG) | Contracción de músculos del tórax | 20 a 500 Hz | Pasa-bajos a 40 Hz |
| Artefactos de movimiento | Presión o tirón sobre los electrodos | Igual que el ECG | Buena colocación + rechazo en el detector |
| Pérdida de contacto | Electrodo seco, gastado o despegado | — | Leads-off del AD8232 + índice de calidad |

Los artefactos de movimiento son los más difíciles: ocupan la misma banda que el ECG, así que ningún filtro puede eliminarlos. Por eso el equipo no intenta filtrarlos, sino **detectarlos y avisar** (estado RUIDO). El capítulo {sec:ruido} muestra cómo se ve cada caso.

# Estado del arte {#estado-arte}

Los equipos que registran el ECG se agrupan en cuatro familias:

- **Electrocardiógrafos de 12 derivaciones:** equipos de consultorio que registran 10 s con 10 electrodos para el diagnóstico. Usan amplificadores de alta resolución (24 bits) con ancho de banda de 0,05 a 150 Hz.
- **Monitores de cabecera o multiparamétricos:** muestran 3 a 12 derivaciones en forma continua junto con SpO₂, presión y respiración, con alarmas. Deben cumplir la norma IEC 60601-2-27.
- **Holter y monitores ambulatorios:** registran 24 h a 14 días en memoria para analizar arritmias después en una PC (IEC 60601-2-47).
- **Dispositivos personales:** registradores de mano, accesorios para el teléfono y relojes inteligentes que toman tiras de 30 s de una derivación para detectar fibrilación auricular.

En el plano de los componentes, los front-ends integrados como el **AD8232** (1 derivación, analógico) o la familia **ADS129x** de Texas Instruments (8 canales, ADC de 24 bits) concentran amplificación, filtrado, RLD y detección de electrodo suelto en un solo chip, lo que hizo posible el auge de los monitores portátiles y de los kits educativos. En el procesamiento, el algoritmo de **Pan y Tompkins** [1] sigue siendo la referencia para detectar el QRS en tiempo real con poco cálculo; las reglas de **Hamilton y Tompkins** [2] lo hicieron más robusto, y los **índices de calidad de señal** [3], [4] se incorporaron en los equipos portátiles para no informar valores falsos cuando el contacto es malo.

Este proyecto se ubica entre el monitor continuo y el registrador ambulatorio: muestra una derivación en forma continua, la graba en una microSD durante toda la sesión y la envía a la PC, con un procesamiento inspirado en esas referencias. La comparación de precios y prestaciones con productos comerciales está en el capítulo {sec:costos}.

# Descripción general del sistema {#sistema}

## Diagrama en bloques del hardware

La {fig:hw} muestra el hardware. Los electrodos llevan la señal al **módulo AD8232**, que la amplifica unas 1100 veces, la filtra entre 0,5 y 40 Hz y la centra en 1,65 V. El **STM32F446RE** la digitaliza a 2 kHz, la filtra, detecta los latidos y distribuye el resultado a cuatro salidas: la **pantalla TFT** (bus paralelo de 8 bits), la **microSD** (SPI), la **PC** (USB) y el puerto serie del ST-LINK. El **teclado** de 4 teclas maneja el menú. Todo se alimenta con los 5 V del USB del ST-LINK, que también sirve para grabar el firmware.

!fig hw | figs/sistema_bloques.png | Diagrama en bloques del hardware. | 16.5

## Arquitectura del software: Escrutar – Procesar – Activar

El software sigue el esquema **Escrutar – Procesar – Activar** visto en la materia ({fig:sw}). Cada etapa corre en tareas separadas de FreeRTOS que se comunican por notificaciones y *stream buffers*, de modo que una salida lenta (la pantalla o la microSD) nunca frena la adquisición:

- **Escrutar:** el timer TIM3 dispara el ADC a 2 kHz y el DMA guarda las muestras sin intervención de la CPU. La tarea del teclado lee las 4 teclas cada 10 ms.
- **Procesar:** la tarea DSP, la de mayor prioridad, filtra cada bloque de 100 ms, detecta los latidos y calcula los parámetros y el índice de calidad.
- **Activar:** las tareas de pantalla, USB y registro en la microSD toman cada bloque de su propio buffer y lo muestran, envían o graban a su ritmo.

!fig sw | figs/software_arq.png | Arquitectura del software: tareas, prioridades y comunicación entre ellas. | 16.5

## El recorrido de un dato

Una muestra de ECG recorre el sistema así:

1. El TIM3 genera un pulso cada 0,5 ms que dispara una conversión del ADC1 sobre PC0.
2. El DMA2 copia el resultado (12 bits) a un buffer circular de 400 posiciones. Al llenarse cada mitad (200 muestras = 100 ms) interrumpe.
3. La interrupción notifica a la tarea DSP, que promedia de a 8 muestras (queda en 250 Hz), resta la continua y aplica el pasa-altos, el pasa-bajos y el pasa-banda de detección.
4. El detector de QRS procesa las 25 muestras nuevas, actualiza la FC y el resto de los parámetros y publica la posición de cada onda R válida.
5. El bloque de 25 muestras filtradas, con su índice absoluto, se copia a los buffers de la pantalla, del USB y de la microSD.
6. La pantalla dibuja una vez por segundo el último latido completo y el panel; la tarea USB arma las líneas de texto para la PC (muestras, parámetros y, si hubo, el latido); la de registro escribe 25 filas en el archivo CSV.

# Hardware y conexionado {#hardware}

## Placa NUCLEO-F446RE

El STM32F446RE tiene un núcleo ARM Cortex-M4 con unidad de punto flotante (FPU) de simple precisión e instrucciones DSP (multiplicación-acumulación en un ciclo, saturación). Funciona a **84 MHz** en este proyecto, con 512 KB de Flash y 128 KB de RAM [6], [8]. La placa Nucleo agrega el programador **ST-LINK/V2-1**, que además ofrece un puerto serie virtual (USART2) y una salida de reloj de 8 MHz (MCO) que se usa como fuente del reloj del sistema [7].

## Módulo AD8232

El AD8232 de Analog Devices es un front-end analógico para ECG de una derivación [5] ({fig:ad8232}):

- **Amplificador de instrumentación (ganancia 100):** amplifica la diferencia entre +IN y −IN y rechaza lo que es común a ambas entradas.
- **Pasa-altos de ≈ 0,5 Hz:** elimina la tensión continua de los electrodos, que puede ser de cientos de mV.
- **Segundo amplificador y pasa-bajos de ≈ 40 Hz:** ganancia total ≈ 1100.
- **RLD (*right leg drive*):** realimenta la tensión de modo común al cuerpo por el electrodo RL.
- **Detección de electrodo suelto (*leads-off*):** las salidas LO+ y LO− pasan a nivel alto si se desconecta un electrodo.
- **SDN (*shutdown*, activo en bajo):** apaga el módulo; consume menos de 1 µA.

!fig ad8232 | figs/ad8232_cadena.png | Cadena analógica simplificada del módulo AD8232. | 16.5

Con ganancia 1100 y un ADC de 12 bits sobre 3,3 V, 1 mV en la piel se convierte en 1,1 V, es decir 1,1 × 4096 / 3,3 ≈ **1365 counts**. Esa constante (`ECG_COUNTS_PER_MV`) se usa para mostrar la amplitud en mV. El rango útil es de ±1,5 mV alrededor del centro; señales mayores saturan el ADC.

## Electrodos: insumos y colocación {#electrodos}

Se usan **electrodos descartables de Ag/AgCl con gel y broche**, el cable de tres derivaciones del kit del AD8232 (rojo, amarillo y verde) y, para preparar la piel, alcohol y gel conductor ({fig:insumos}). La calidad del contacto es lo que más influye en la señal: un electrodo nuevo sobre piel limpia tiene una impedancia de pocos kΩ; uno usado, seco o sobre vello puede superar los cientos de kΩ y convertir el cable en una antena [16].

!fig insumos | figs/insumos.png | Insumos usados en las pruebas (cuadros del video de preparación). | 16

Procedimiento de colocación ({fig:electrodos-foto}):

1. Limpiar las tres zonas con alcohol y dejar secar. Si hay mucho vello, recortarlo.
2. Usar **electrodos nuevos**. Si el gel del electrodo está seco, agregar una capa fina de gel conductor.
3. **RA (rojo):** debajo de la clavícula derecha. **LA (amarillo):** debajo de la clavícula izquierda, a la misma altura. **RL (verde):** abdomen inferior izquierdo, sobre una zona sin músculo.
4. Conectar los broches antes de pegar el electrodo, para no presionarlo sobre la piel después.
5. Sujetar los cables con cinta de papel formando un bucle de alivio, de modo que un tirón no llegue al electrodo.
6. Durante la medición permanecer quieto, sentado y sin hablar, con la notebook desenchufada de la red.

!fig electrodos-foto | figs/electrodos_foto.png | Colocación real de los electrodos (cuadros del video de colocación; la imagen de la cámara frontal se espejó para mostrar la vista de frente: la derecha del paciente queda a la izquierda). | 14

## Shield TFT con lector microSD

El shield se enchufa en los conectores tipo Arduino de la Nucleo. La pantalla de 2,4" usa el controlador **ILI9341** (240 × 320 píxeles, color de 16 bits RGB565) con un bus **paralelo de 8 bits tipo 8080** [14]. El lector microSD del mismo shield se conecta por **SPI1**. El shield que se consiguió es la versión paralela: el anteproyecto preveía la versión SPI de la pantalla (capítulo {sec:cumplimiento}).

## Teclado de membrana 1×4

Un teclado de membrana de 4 teclas con un común, enchufado con una tira de 5 pines en la fila de pines pares de CN10 (pines 20 a 28). El común va a GND (CN10-20) y cada tecla a un GPIO configurado como entrada con *pull-up* interno: suelta se lee 1, apretada 0. Las pistas del teclado no siguen el orden de los números impresos: el orden real, verificado en la placa, es 3-4-1-2 a partir del común, y el código lo tiene en cuenta ({tab:pines}).

## Conexión USB a la PC

El USB OTG FS del STM32 usa **PA11 (D−)** y **PA12 (D+)**, que en la Nucleo no tienen conector. Se usó un cable USB de datos cortado: verde (D+) a CN10-12, blanco (D−) a CN10-14 y negro (GND) a CN10-9. El rojo (VBUS, 5 V de la PC) queda **sin conectar**, porque la placa ya se alimenta por el ST-LINK y unir dos fuentes de 5 V podría hacer circular corriente entre la PC y la placa. El firmware detecta la conexión por el estado del protocolo USB, no por VBUS.

## Árbol de reloj {#reloj}

El USB necesita exactamente 48 MHz (± 0,25 %), una precisión que el oscilador interno HSI (± 1 %) no garantiza. Por eso el sistema toma como fuente el **HSE de 8 MHz** que entrega el ST-LINK por su salida MCO (modo *bypass*) y genera con el PLL 84 MHz para la CPU y 48 MHz para el USB ({fig:reloj}). Como en la etapa de avance el HSE no arrancaba en una de las placas, se agregó un **respaldo automático**: si la configuración del HSE falla, el módulo `ecg_clock.c` arma el mismo árbol desde el HSI y el equipo arranca igual. El menú DIAGNÓSTICO muestra qué fuente se está usando.

!fig reloj | figs/reloj.png | Árbol de reloj: fuente HSE del ST-LINK con respaldo HSI y frecuencias resultantes. | 16.5

## Tabla de pines {#pines}

!tab pines | Asignación de pines (definidos en CubeMX, archivo main.h). | 1.9,2.6,1.9,3
| Señal | Pin | Periférico | Función |
| AD8232 OUTPUT | PC0 (A5) | ADC1_IN10 | Señal de ECG amplificada |
| AD8232 LO+ / LO− | PC10 / PC11 | GPIO entrada, pull-down | Alto = electrodo LA / RA desconectado |
| AD8232 SDN | PC12 | GPIO salida | Bajo = módulo apagado |
| LCD D0 … D7 | PA9, PC7, PA10, PB3, PB5, PB4, PB10, PA8 | GPIO salida | Bus de datos de 8 bits (repartido en 3 puertos) |
| LCD RD / WR | PA0 / PA1 | GPIO salida | Lectura (fija en 1) / pulso de escritura |
| LCD RS / CS / RST | PA4 / PB0 / PC1 | GPIO salida | Comando o dato / selección / reset |
| SD SCK / MISO / MOSI | PA5 / PA6 / PA7 | SPI1 (AF5) | Datos de la microSD |
| SD CS | PB6 | GPIO salida | Selección de la tarjeta |
| Teclas 1 / 2 / 3 / 4 | PB15 / PB14 / PB2 / PB1 (CN10-26 / 28 / 22 / 24) | GPIO entrada, pull-up | APAGAR / PAUSA / PLAY / MENÚ (y ATRÁS / SUBIR / BAJAR / OK) |
| USB D− / D+ | PA11 / PA12 (CN10-14 / 12) | USB OTG FS (AF10) | Comunicación con la PC (CDC) |
| USART2 TX / RX | PA2 / PA3 | USART2 (AF7) | Puerto serie virtual del ST-LINK (921600 baudios) |
| SWDIO / SWCLK | PA13 / PA14 | SWD | Programación y depuración |

## Configuración en STM32CubeMX

La configuración de periféricos se hizo con STM32CubeMX (archivo .ioc), que genera el código de inicialización [27]. Todo el código propio está en módulos aparte o dentro de los bloques USER CODE, porque al regenerar el proyecto CubeMX borra lo que esté fuera de ellos (se perdió código dos veces antes de adoptar esta regla).

!tab cubemx | Configuración de periféricos en CubeMX. | 1.4,3.6,3
| Periférico | Configuración | Por qué |
| Reloj (RCC) | HSE bypass 8 MHz → PLL (M = 8, N = 336, P = 4, Q = 7) → 84 MHz y 48 MHz. APB1 = 42 MHz, APB2 = 84 MHz | Reloj exacto para el USB; respaldo HSI por software |
| TIM3 | Prescaler 8399, período 4, TRGO = Update | 84 MHz / 8400 / 5 = 2000 Hz exactos |
| ADC1 | Canal 10 (PC0), 12 bits, PCLK2/4 = 21 MHz, 480 ciclos de muestreo, disparo TIM3 TRGO, DMA circular | Muestreo sincronizado con el timer; 480 ciclos cargan el capacitor aunque la fuente tenga impedancia alta |
| DMA2 Stream0 | Periférico → memoria, 16 bits, circular, interrupción con prioridad 5 | Llena el doble buffer sin CPU; prioridad ≥ 5 para poder usar FreeRTOS en la ISR |
| SPI1 | Maestro, 8 bits, modo 0, NSS por software | Modo que pide la SD; el driver cambia la velocidad (328 kHz / 10,5 MHz) |
| USB_OTG_FS | Device only, clase CDC, VID 0483 / PID 5740, producto «ECG TD2 UTN FRBA» | Puerto COM virtual sin driver adicional en Windows 10/11 |
| USART2 | 921600 baudios, 8N1 | Enviar 250 muestras/s como texto al Serial Plotter |
| GPIO | LO± con pull-down; SDN salida; bus del LCD push-pull de alta velocidad; teclas con pull-up | Sin módulo, LO± leen «conectado» en vez de flotar |
| Base de tiempo HAL | TIM4 | El SysTick lo usa FreeRTOS |
| FreeRTOS | CMSIS-RTOS v2, heap_4 de 32 KB, tick 1 kHz, control de desborde de pila nivel 2 | Capítulo {sec:rtos} |
| FatFs | Driver «User-defined», _FS_REENTRANT = 1, nombres 8.3, sector 512 | Acceso seguro desde tareas; ECG_0001.CSV entra en 8.3 |

# Adquisición de la señal {#adquisicion}

## Muestreo disparado por hardware

El ADC no lo arranca el software: lo dispara el **TIM3** cada 0,5 ms por su salida TRGO. Así el intervalo entre muestras es exacto e independiente de lo que esté haciendo la CPU, que es la condición para que los filtros digitales tengan la respuesta de diseño. La frecuencia de 2 kHz es 8 veces la de trabajo (250 Hz): el exceso se aprovecha para promediar y bajar el ruido ({sec:decimacion}).

## DMA circular y doble buffer

El DMA2 copia cada conversión a un buffer de 400 muestras en modo circular e interrumpe dos veces por vuelta: al llenar la primera mitad y al llenar la segunda. Mientras la CPU procesa una mitad, el DMA llena la otra (técnica *ping-pong*, {fig:pingpong}). Cada mitad tiene 200 muestras = 100 ms, que es el período de toda la cadena de procesamiento.

!fig pingpong | v2media/fig_07.png | Diagrama de tiempos del doble buffer: el DMA escribe una mitad mientras la tarea DSP procesa la otra. | 16

## De la interrupción a la tarea

La interrupción del DMA no procesa nada: solo avisa a la tarea DSP con una **notificación directa**, el mecanismo más liviano de FreeRTOS para despertar una tarea desde una ISR. Cada mitad tiene su propio bit, de modo que si la tarea se atrasara y llegaran las dos juntas, se procesan ambas en orden y se cuenta el evento ({cod:isr}).

!src isr | Core/Src/ad8232.c | HAL_ADC_ConvHalfCpltCallback | Interrupción de media transferencia del DMA (ad8232.c).

!src dsploop | Core/Src/ecg_dsp.c | L302-L321 | Lazo de la tarea DSP: espera la notificación y procesa la mitad que corresponde.

## Electrodos sueltos, apagado y saturación

Antes de procesar cada bloque se leen LO+ y LO− directamente del registro IDR. Si alguno está en alto, la salida del AD8232 no tiene sentido: se **ponen a cero los estados de todos los filtros y del detector**, el bloque se envía con ceros y el estado pasa a LEAD OFF. Sin este borrado, al reconectar el electrodo el pasa-altos tardaba segundos en descargar el escalón guardado. Si la medición se apaga desde el teclado, además se lleva SDN a bajo (el AD8232 consume menos de 1 µA). Por último se cuentan las muestras que tocan los rieles del ADC (por debajo de 100 o por encima de 3995 counts): si más de la mitad del bloque está en el riel, el ADC **satura** y el detector deja de aceptar latidos durante 1 s.

## Sobremuestreo y decimación {#decimacion}

Cada 8 muestras crudas se promedian en una («boxcar»). El promedio de 8 es un filtro pasa-bajos con ceros en los múltiplos de 250 Hz, que actúa como **anti-alias** antes de bajar la frecuencia a 250 Hz, y reduce el ruido aleatorio del ADC en √8 ≈ 2,8 veces (1,5 bits efectivos más) [23], [24]. Un efecto adicional útil: el USB genera un pulso de sincronismo cada 1 ms (1 kHz), múltiplo de 250 Hz, y cae justo en un cero del promedio. A continuación se resta el centro del ADC (2048 counts = 1,65 V) para que los filtros trabajen sobre una señal centrada en cero.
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

!figs layout | figs/pantalla_layout.png ; figs/monitor_foto.png | Distribución de la pantalla (izquierda) y pantalla real midiendo (derecha). | 16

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

!fig pantallas | figs/pantallas_equipo.png | Pantallas del equipo tomadas del video de demostración: a) monitor, b) medición detenida, c) menú principal, d) ganancia, e) filtro, f) grabación SD, g) alarmas de FC, h) diagnóstico, i) tarjeta microSD y adaptador. | 16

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

## USB CDC: un puerto serie virtual

El STM32F446 tiene un controlador **USB OTG Full Speed** (12 Mbit/s). Se configuró como dispositivo de clase **CDC** (*Communications Device Class*): la PC lo ve como un puerto serie («Dispositivo serie USB (COMx)») sin instalar drivers, con VID 0483 y PID 5740 de STMicroelectronics y el nombre de producto «ECG TD2 UTN FRBA». CubeMX genera la pila USB (middleware de ST); el código propio está en `ecg_usb.c` y en los bloques USER CODE de `usbd_cdc_if.c`.

## Protocolo

Cada 100 ms el equipo envía un bloque de líneas de texto ASCII, fácil de leer con cualquier terminal y de depurar ({tab:proto}). El texto ocupa unos 3,5 KB/s, nada frente a la capacidad del USB FS.

!tab proto | Líneas del protocolo USB (una por renglón, terminadas en \n). | 0.6,3,3.4
| Tipo | Formato | Contenido |
| I | I,ECG_TD2,ver,250,1365 | Identificación, frecuencia de muestreo y counts por mV (cada 2 s) |
| E | E,base,s0,s1,…,s24 | Índice absoluto de la primera muestra y las 25 muestras del bloque |
| B | B,r_abs | Nuevo latido válido: índice absoluto de la onda R |
| P | P,bpm,rr,qrs,r×100,var,reg,sqi,cc,lead,meas,pausa,rec,alarma,iir | Parámetros y estado del equipo (los mismos que la pantalla) |

## Tarea USB

La tarea USB (prioridad 20) recibe del DSP el mismo bloque que la pantalla, por su propio StreamBuffer. Si no hay PC conectada, descarta los bloques sin trabajar. Como `CDC_Transmit_FS` no copia los datos, se usan **dos buffers alternados**: mientras uno se transmite, se arma el siguiente en el otro. Si la PC no lee durante 20 ms, el bloque se descarta y se cuenta, de modo que una PC lenta nunca frena al equipo.

!src usbtask | Core/Src/ecg_usb.c | L173-L199 | Envío con doble buffer y descarte si la PC no lee (ECG_USB_Task).

## Conexión física

Como la Nucleo no tiene conector para el USB del STM32, se usó un cable USB cortado soldado a los pines de CN10 (capítulo {sec:hardware}). La conexión se detecta por el estado del protocolo (dispositivo configurado por la PC) y el encabezado de la pantalla muestra USB cuando la PC abrió el puerto.

# Interfaz gráfica de PC {#gui}

## Objetivo y tecnología

La interfaz `ecg_monitor_usb.py` está escrita en **Python 3** con Tkinter (ventana), Matplotlib (gráficos), NumPy y pySerial. Un solo programa sirve para dos usos:

- **En vivo:** recibe el protocolo USB y muestra los últimos 5 s de ECG sobre papel de ECG, con los latidos marcados y el mismo panel que el equipo. Puede grabar lo recibido en un CSV en la PC.
- **Visor de archivos:** abre los registros de la microSD (`ECG_nnnn.CSV`) o de la PC, con reproducción, saltos de 5 s, velocidad, navegación entre eventos y una tendencia de la FC de todo el registro en la que un clic lleva a ese momento.

Además tiene un modo **demo** que simula el envío USB con un registro real, para mostrar la interfaz sin la placa.

!fig guidemo | figs/gui_demo.png | Interfaz de PC en modo en vivo (demo con el registro real ECG_0003): ECG con las ondas R marcadas y panel de parámetros. | 16

!fig guiarch | figs/gui_archivo.png | Visor de registros: el mismo archivo grabado en la microSD, con controles de reproducción y la tendencia de FC de toda la sesión (la línea blanca es la posición actual). | 16

## Funcionamiento

Un hilo lee el puerto serie y separa las líneas; el hilo de la ventana actualiza el gráfico 10 veces por segundo. Cada línea se valida (tipo, cantidad de campos, índice consecutivo): las líneas con error y los bloques perdidos se cuentan y se muestran abajo a la derecha, y deben quedar en 0. El resumen de un archivo incluye duración, eventos, FC media/mínima/máxima, porcentaje de señal confiable, cantidad de latidos y un índice de ruido. La instalación y el uso paso a paso están en el **Manual de usuario**.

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
| Flash | 114 KB | 512 KB (22 %) | HAL, FreeRTOS, FatFs, CMSIS-DSP, pila USB y fuentes |
| RAM estática | 59 KB | 128 KB (46 %) | Incluye el heap de FreeRTOS (32 KB) |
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
| ecg_usb.c / .h, usbd_cdc_if.c | Tarea USB y protocolo |
| ecg_clock.c / .h | Respaldo HSE → HSI del reloj |
| ecg_config.h | Frecuencias, tamaños, prioridades y pilas |
# Resultados {#resultados}

## Funcionamiento general

El equipo final funciona como un sistema completo: al conectar el USB del ST-LINK arranca en el monitor, mide, dibuja un latido por segundo con el panel actualizado, responde al teclado y al menú, graba en la microSD y envía todo a la PC. El recorrido completo está filmado en los videos del capítulo {sec:videos}. En la demostración del 15/12/2026 el monitor y la interfaz mostraron FC de 65 a 67 lpm, R-R de 896 a 912 ms, QRS de 54 a 60 ms y onda R de 1,2 mV, con estado OK y ritmo REGULAR, sin líneas con error ni bloques perdidos en la recepción ({fig:guivideo}).

!fig guivideo | figs/gui_video.png | Interfaz de PC conectada al equipo durante la demostración (cuadros del video): a) señal limpia, b) ruido de alta frecuencia detectado como RUIDO, c) deriva de línea de base por movimiento, con la FC todavía válida. | 16.5

## Prueba con electrodos nuevos

La prueba de referencia se hizo con electrodos nuevos, una capa fina de gel sobre la piel limpiada con alcohol y los cables sujetos con cinta. Durante la prueba se movió el brazo y se presionaron los electrodos a propósito. La sesión quedó en **ECG_0003.CSV** (348 s). Durante los primeros 92 s, mientras se terminaban de acomodar electrodos y cables, no hubo ECG: el equipo mostró RUIDO y «---», que es lo correcto. Desde el segundo 95 hasta el final la señal se mantuvo limpia a pesar de los movimientos ({fig:ecg0003}, {tab:medidas}).

!fig ecg0003 | v2media/fig_25.png | Sesión ECG_0003: detalle de 6 s, registro completo, FC mostrada por la placa (azul) y calculada en la PC con el mismo algoritmo (naranja), y estado de la señal (rojo = LEAD OFF, amarillo = RUIDO, verde = OK). | 15

!tab medidas | Mediciones del equipo con señal limpia (sesión ECG_0003, 253 s). | 1.6,1.4,2,1.8
| Parámetro | Mediana | Mínimo – máximo | Referencia |
| FC | 76 lpm | 68 – 87 lpm | 60 a 100 lpm |
| R-R | 788 ms | 688 – 888 ms | 600 a 1000 ms |
| QRS | 59 ms | 49 – 72 ms | < 120 ms |
| Onda R | 1,55 mV | 1,34 – 1,77 mV | 0,5 a 2,0 mV |

Como referencia externa se filmó una pulsera Huawei Band 6: marcó 81 lpm mientras el monitor mostraba entre 76 y 82 lpm ({fig:huawei}). La pulsera mide por fotopletismografía y promedia varios segundos, así que una diferencia de pocos latidos por minuto es esperable.

!fig huawei | v2media/fig_26.jpg | Pulsera comercial (81 lpm) y el monitor unos segundos después (82 lpm, R-R 736 ms, QRS 72 ms, R 1,50 mV). | 11

## Placa contra modelo

Se volvió a calcular la FC en la PC con el mismo algoritmo a partir del ECG grabado. La placa y la PC coincidieron en el **100 %** de los segundos en mostrar o no la FC, y cuando ambas la mostraban difirieron en ±2 lpm o menos el **98,8 %** de los segundos (la placa graba cada fila hasta 0,4 s después de la muestra). Esto confirma que el firmware hace en tiempo real lo mismo que el modelo validado. La interferencia de 50 Hz quedó 48 dB por debajo de la banda del QRS.

## Tiempo real y diagnóstico

!tab diag | Variables de diagnóstico durante la prueba (menú DIAGNÓSTICO y Live Expressions). | 2.6,1.4,3.6
| Variable | Valor | Interpretación |
| dsp_cycles_max | 135 612 ciclos | Peor caso: 1,6 ms de los 100 ms disponibles (1,6 % de la CPU) |
| dsp_overrun_count | 0 | La tarea DSP nunca se atrasó |
| disp_gap_count | 0 | La pantalla no perdió ningún bloque |
| ecg_sqi_ok / ecg_sqi_cc | 1 / 100 | Señal limpia; latidos iguales a la plantilla |
| sd_logging_ok / sd_fresult / sd_write_errors | 1 / 0 / 0 | Registro en la microSD sin errores |

## Registros analizados con el visor

!tab registros | Resumen de los registros calculado por la interfaz de PC (índice de ruido: variación típica entre muestras consecutivas). | 2.6,1.1,1.6,1.3,1.2
| Registro | Duración | FC media (mín.–máx.) | Señal confiable | Índice de ruido |
| ECG_0003.CSV (microSD, electrodos nuevos) | 348 s | 76 lpm (68–87) | 73 % | 8,4 µV |
| ECG_LOG.CSV (microSD, firmware inicial sin índice de calidad, electrodos usados) | 249 s | 104 lpm (27–250): valores falsos por ruido | no aplica | 10,8 µV |
| PC 15/12 10:06 (en vivo) | 19 s | 64 lpm (62–66) | 100 % | 4,7 µV |
| PC 15/12 10:13 (en vivo) | 20 s | 69 lpm (61–77) | 90 % | 8,5 µV |
| PC 15/12 10:36 (en vivo) | 13 s | 65 lpm (60–71) | 65 % | 10,7 µV |
| PC 15/12 11:02 (en vivo, con tramos de ruido) | 323 s | 64 lpm (56–80) | 37 % | 13,1 µV |

El último registro incluye tramos con un electrodo despegado, contacto intermitente y movimiento (capítulo {sec:ruido}), por eso su porcentaje de señal confiable es bajo. El registro ECG_LOG muestra el defecto del detector inicial, que informaba frecuencias imposibles cuando no había ECG y que motivó el índice de calidad. El índice de ruido sirve para comparar registros tomados con el mismo filtro: el más bajo corresponde a la medición en reposo con electrodos recién colocados.

# El ruido: cómo se ve y por qué aparece {#ruido}

Durante el desarrollo, casi todos los problemas de «ruido» resultaron ser **problemas de contacto de los electrodos** y no del procesamiento. Este capítulo muestra cómo se ve cada caso en la pantalla y en la interfaz, para reconocerlo y corregirlo.

!fig ruido | figs/ruido_casos.png | Casos de ruido en registros reales (6 s cada uno; sombreado rojo = LEAD OFF). | 13.3

!figs ruidogui | figs/gui_archivo_ruido.png ; figs/gui_leadoff.png | Interfaz de PC: tramo sin ECG mientras se acomodaban los electrodos, estado RUIDO (izquierda), y electrodo despegado, estado LEAD OFF y trazo plano (derecha). | 16.5

!tab causas | Causas de ruido, cómo se ven y qué hacer. | 2.1,2.5,1.4,2.6
| Causa | Cómo se ve | Estado | Qué hacer |
| Electrodo despegado o cable suelto | Trazo plano en cero (los filtros se reinician) | LEAD OFF | Volver a pegar o reemplazar el electrodo; revisar el broche |
| Electrodo reutilizado o con el gel seco | Contacto intermitente: alterna LEAD OFF con ruido de ≈ 0,2 mV; QRS que aparecen y desaparecen | LEAD OFF / RUIDO | Usar electrodos nuevos (son descartables) y una capa fina de gel |
| Piel sin limpiar o con vello | Ruido permanente y deriva lenta | RUIDO | Limpiar con alcohol, dejar secar, recortar vello |
| Movimiento o tirón de los cables | Ondas lentas grandes y picos; si saturan, el detector espera 1 s | RUIDO u OK | Sujetar los cables con cinta y bucle de alivio; quedarse quieto |
| Hablar o contraer el tórax | Ruido rápido (EMG) sobre todo el trazo | RUIDO | Relajarse, no hablar, apoyar la espalda |
| Electrodo sobre músculo o hueso | Señal chica o con mucho EMG | RUIDO | Pegar debajo de la clavícula, en zona blanda |
| RA y LA intercambiados | ECG invertido (R hacia abajo) | OK | Corregir colores; en la PC se puede usar Invertir |
| RL despegado | Más 50 Hz y deriva | RUIDO | Revisar el electrodo verde |
| Notebook enchufada o cables de red cerca | 50 Hz (el FIR lo atenúa 59 dB) | OK o RUIDO | Usar la notebook con batería y alejarse de cables |

!ok En las pruebas el ruido **no produjo valores falsos** ({tab:valid}): el índice de calidad (capítulo {sec:detector}) muestra «---» y RUIDO, y la alarma de FC, que solo se evalúa con señal confiable, no se dispara. Lo que sí pasa es que el equipo deja de informar mientras el ruido dure.

# Cumplimiento del anteproyecto {#cumplimiento}

La {tab:cumpl} compara el anteproyecto (firmado el 04/05/2026) con lo realizado; cada diferencia se debe a una decisión técnica explicada en la tabla.

!tab cumpl | Comparación entre el anteproyecto y el proyecto final. | 2.35,1.05,4.6
| Ítem del anteproyecto | Estado | Comentario |
| STM32F446RE (Nucleo-64) con FreeRTOS multitarea y prioridades | Cumplido | 5 tareas propias con prioridades justificadas, notificaciones, colas y stream buffers |
| CPU a 180 MHz | Modificado | 84 MHz: la CPU se usa solo al 1,6 % y el PLL da a la vez los 48 MHz exactos del USB |
| Kit AD8232, 3 electrodos RA, LA, RL, leads-off | Cumplido | LO+ y LO− leídos en cada bloque; SDN para apagar el módulo |
| ADC de 12 bits disparado por timer; muestras de 16 bits | Cumplido | TIM3 + DMA circular con doble buffer; int16 en pantalla, USB y microSD |
| Muestreo a 500 Hz | Modificado | 2 kHz con promedio de 8 → 250 Hz: anti-alias y √8 menos ruido; 250 Hz alcanza para la banda de 0,5–40 Hz |
| Quitar la continua restando el valor medio | Modificado | Se resta Vs/2 fija y el pasa-altos de 0,5 Hz quita el resto, sin el retardo de un promedio |
| Notch IIR de 50 Hz | Cumplido | Seleccionable desde el menú; por defecto se usa un FIR que también elimina 50 Hz sin deformar el QRS |
| Pasa-banda 0,5–40 Hz (HP 1.er orden + LP IIR 2.º orden) | Cumplido y mejorado | HP Butterworth 2.º orden; LP FIR de 83 coeficientes o Butterworth de 4.º orden |
| Detección de QRS simplificada, R-R y BPM | Cumplido y ampliado | Pan-Tompkins + Hamilton-Tompkins + índice de calidad; además QRS, onda R y variabilidad |
| Comunicación serie intraplaca: pantalla por SPI con DMA | Modificado | La pantalla conseguida es paralela (8080, optimizada con BSRR); la comunicación serie intraplaca se cumple con SPI1 hacia la microSD y USART2 hacia el ST-LINK |
| Display gráfico TFT 2,4" ILI9341 240 × 320 | Cumplido | Trazo en modo latido, FC y estado de electrodos y USB |
| Teclado 1×4: encender/apagar, pausa, play, menú | Cumplido y ampliado | Teclas soft y menú con ganancia, filtro, grabación, alarmas y diagnóstico |
| USB CDC con la PC (puerto COM virtual) en tiempo real | Cumplido | Protocolo de texto e interfaz gráfica en Python |
| Transmitir las muestras guardadas en la memoria del módulo de pantalla | Cumplido | Registro continuo en la microSD del shield; los archivos se abren en el visor de la interfaz |
| Baseboard para interconectar módulos y reducir ruido | No realizado | Se usaron los módulos con cables Dupont. El ruido observado resultó ser de contacto de electrodos y no de cableado. Queda como mejora |
| Gabinete plástico con ventana y conectores | No realizado | Queda como mejora (capítulo {sec:conclusiones}) |
| Fines educativos, no comerciales | Cumplido | Ver advertencias |

**Agregados no previstos:** un archivo por sesión con marcas de eventos, índice de calidad de señal, alarmas de FC, pantalla de diagnóstico, respaldo del reloj, visor de registros y modo demo en la PC, y validación del detector en PC con el mismo código C.

# Costos y análisis de mercado {#costos}

## Costo de materiales del prototipo

La {tab:bom} lista los materiales del prototipo con precios de referencia de distribuidores internacionales en dólares (consultados en diciembre de 2026). Se usan dólares porque casi todos los componentes son importados y su precio local sigue al tipo de cambio; con el dólar oficial del Banco Nación de diciembre de 2026 (≈ ARS 1655 por USD [40]) el total equivale a unos ARS 146 000, pero en el mercado local los precios suelen ser más altos por impuestos de importación y márgenes de reventa.

!tab bom | Costo de materiales del prototipo (precios unitarios de referencia). | 3,0.6,1.2,2.4
| Componente | Cant. | USD | Fuente / comentario |
| NUCLEO-F446RE (incluye ST-LINK) | 1 | 14,85 | DigiKey [29] |
| Kit AD8232 con cable de 3 derivaciones y electrodos | 1 | 20,00 | Módulo SparkFun USD 24,41 [30]; kits genéricos 17–25 |
| Shield TFT 2,4" ILI9341 con lector microSD | 1 | 12,75 | BuyDisplay [31] |
| Teclado de membrana 1×4 | 1 | 2,95 | Adafruit 1332 [32] |
| Electrodos 3M Red Dot 2560 (bolsa de 50) | 1 | 16,49 | Walmart [33]; rango 9–23 |
| Tarjeta microSD 32 GB | 1 | 10,00 | Estimado |
| Cable USB, cables Dupont, cinta | — | 5,00 | Estimado |
| Gel conductor y alcohol | — | 6,00 | Estimado |
| **Total materiales** |  | **88,04** |  |

!fig costos | figs/costos.png | Distribución del costo de materiales del prototipo. | 13

Los insumos (electrodos y gel) son el **26 %** del costo y se consumen: cada sesión usa 3 electrodos, unos USD 1 por sesión. El costo de los materiales es bajo frente al de las **horas de ingeniería**. Como referencia, si el desarrollo insumió del orden de 400 horas entre los tres integrantes (estimación del grupo) y se valoriza la hora de un ingeniero junior en USD 10, el costo de ingeniería sería de unos USD 4000, 45 veces el de los materiales. En un producto, ese costo se reparte entre todas las unidades fabricadas.

## Costo estimado de una versión producto

Un producto no usaría placas de desarrollo: llevaría una placa propia con el microcontrolador, el AD8232 y la pantalla. La {tab:serie} estima el costo por unidad para una serie de 100 equipos. Solo el precio del microcontrolador es de una cotización [34]; el resto son estimaciones del grupo y deben confirmarse con cotizaciones.

!tab serie | Estimación del costo por unidad en una serie de 100 equipos (orden de magnitud). | 3.2,1.3,3.5
| Ítem | USD por unidad | Comentario |
| STM32F446RET6 | 3,1 | LCSC, 160+ unidades [34] |
| AD8232 y componentes del front-end | 5 | Estimado |
| Pantalla TFT 2,4" sin shield | 5 | Estimado |
| Placa de circuito impreso de 2 capas | 2 | Estimado |
| Componentes pasivos, conectores, teclado, zócalo microSD | 6 | Estimado |
| Fuente / aislamiento USB, batería opcional | 8 | Estimado; necesario para uso seguro con PC |
| Gabinete plástico y cable de derivaciones | 10 | Estimado |
| Armado y prueba | 6 | Estimado |
| **Total estimado** | **≈ 45** | Sin certificación, garantía ni comercialización |

## Análisis de mercado

La {fig:mercado} compara el costo del prototipo con productos comerciales que registran el ECG ({tab:mercado}). Los precios son de referencia, tomados de publicaciones de venta en diciembre de 2026.

!tab mercado | Productos comparables (precios de referencia en USD). | 2.4,1,3.6
| Producto | Precio | Prestaciones y diferencias con este proyecto |
| Contec PM10 [35] | ≈ 79 | Registrador de mano de 1 derivación, tiras de 30 s, pantalla; certificado. No muestra en forma continua |
| KardiaMobile 6L [36] | ≈ 129 | 6 derivaciones con el teléfono, 30 s, detección de fibrilación auricular aprobada por FDA |
| Holter Contec TLC9803 [37] | ≈ 285 | 3 canales, 24 h en memoria, análisis en PC; sin pantalla en vivo |
| Monitor Contec CMS8000 [38] | ≈ 269–299 | Multiparamétrico (ECG, SpO₂, presión, temperatura) con alarmas; uso hospitalario |
| Apple Watch Series 11 [39] | desde 399 | ECG de 30 s de 1 derivación, además de las funciones de reloj |
| **Este prototipo** | **≈ 88** (materiales) | 1 derivación continua, FC y parámetros del latido, índice de calidad, alarmas, registro ilimitado en microSD y PC. No certificado |

!fig mercado | figs/mercado.png | Precio de referencia de productos comerciales comparados con el costo de materiales del prototipo. | 13

**Conclusiones del análisis:**

- **Como dispositivo médico, el prototipo no es comercializable** sin un rediseño: en Argentina un monitor de ECG requiere registro ante la ANMAT y cumplir normas de seguridad eléctrica (IEC 60601-1) y particulares de monitores (IEC 60601-2-27). El costo de certificación y ensayos supera ampliamente al de los materiales y solo se justifica con volúmenes grandes.
- **En el mercado de consumo** compite con registradores de 1 derivación de USD 80 a 130 ya certificados, con los que no tendría ventaja de precio una vez sumados gabinete, certificación y margen.
- **El nicho realista es educativo y de investigación:** un kit abierto para laboratorios de bioingeniería y electrónica, donde se valora acceder a la señal, al código y al procesamiento. Ahí el costo de unos USD 45 a 90 por equipo es competitivo y no requiere certificación como dispositivo médico, siempre que se use con alimentación aislada y con la advertencia de no diagnosticar.
- La diferencia de este proyecto frente a los kits educativos básicos del AD8232 (que solo entregan la señal analógica) es el sistema completo: procesamiento en tiempo real, detector validado, índice de calidad, registro y software de PC.

# Cronograma {#cronograma}

La {fig:gantt} resume las etapas del proyecto. El desarrollo se concentró entre agosto y diciembre: primero la base (CubeMX, FreeRTOS, pantalla), luego la adquisición y los filtros, la microSD y el detector, y al final el teclado con el menú, el USB con la interfaz de PC y la documentación.

!fig gantt | figs/gantt.png | Cronograma real del proyecto. | 16

# Problemas encontrados y soluciones {#problemas}

La {tab:probs} resume los problemas que aparecieron durante el desarrollo. Muchos son errores típicos de sistemas embebidos y conviene conocerlos.

!tab probs | Problemas y soluciones. | 2.4,2.8,2.8
| Problema | Causa | Solución |
| Se perdía la mitad de las muestras | Un if/else procesaba una sola mitad del DMA si llegaban las dos notificaciones juntas | Procesar ambas mitades en orden y contar el evento |
| El programa se colgaba al mostrar números | sprintf con %f desbordaba la pila | Más pila y control de desborde de FreeRTOS; el menú y el USB sin printf |
| LEAD OFF aleatorio | Pines LO+/LO− flotantes | Resistencias pull-down internas |
| Conflicto en PA5 | PA5 es el LED LD2 y además SCK del SPI1 | ADC movido a PC0 (canal 10) |
| El ADC dejó de dispararse | «Reset configuration» de CubeMX borró el disparo por TIM3 | Restaurar ExternalTrigConv = T3_TRGO |
| La placa no arrancaba con HSE | El reloj del ST-LINK (MCO) no llegaba en una placa | Respaldo automático a HSI (ecg_clock.c) |
| El USB no enumeraba con HSI | El USB exige 48 MHz ± 0,25 % | HSE de 8 MHz del ST-LINK y PLL Q = 7 |
| Código borrado al regenerar | Estaba fuera de los bloques USER CODE | Todo dentro de USER CODE y la aplicación en módulos propios |
| La librería de filtros recibida no filtraba | Era una plantilla con un coeficiente en 0 | Filtros diseñados con SciPy y verificados |
| FC de 120 lpm a los 10 s | El umbral bajaba y se contaban las ondas T | Seguir el pico del candidato, umbral en amplitud, regla de onda T |
| Latidos perdidos al respirar | La amplitud del QRS varía con la respiración | Umbral sobre el RMS, searchback y FC por mediana |
| QRS de 32 ms (imposible) | Ancho medido con un umbral simple | Delineación con tramos isoeléctricos |
| «Basura» en pantalla cada 1 s | Tarea de pantalla saturada: se perdían bloques | Bus con tablas BSRR, panel con caché, detección de huecos |
| FatFs no reconocía la tarjeta | La plantilla de user_diskio devolvía «no lista» | USER_status devuelve el estado real |
| No se podía formatear la SD de 64 GB en FAT32 | Windows no formatea FAT32 > 32 GB | Partición de 32000 MB con diskpart |
| FC falsa con ruido (79 % del tiempo sin ECG) | El detector no evaluaba la calidad de la señal | Índice de calidad de señal de Orphanidou |
| El registro anterior se perdía al reiniciar | Se abría siempre el mismo archivo | Un archivo nuevo por sesión (ECG_nnnn.CSV) |
| Transitorio de 1–2 s al reconectar | El pasa-altos arrancaba con un escalón | Pre-carga del estado del filtro |
| Ruido amplificado en pantalla | La ganancia automática subía con el ruido | Ganancia solo con latidos válidos |
| Teclas que no correspondían al número impreso | Las pistas del teclado siguen el orden 3-4-1-2 | Mapeo verificado con multímetro en ecg_keys.c |
| Datos corruptos por USB | CDC_Transmit_FS no copia el buffer | Doble buffer: se arma uno mientras se envía el otro |
| «Ruido» con el electrodo bien pegado | Electrodos gastados: contacto intermitente | Electrodos nuevos, piel limpia, cables sujetos (capítulo {sec:ruido}) |

# Videos de demostración {#videos}

Los siguientes videos muestran el equipo funcionando. Están publicados en YouTube; los enlaces se completan en la {tab:videos}.

!tab videos | Videos del proyecto. | 0.5,2.2,1.05,3.35,1.6
| N.º | Título | Duración | Contenido | Enlace |
| 1 | Monitor de ECG: equipo, microSD e interfaz de PC | 4:04 | Presentación del equipo armado, la tarjeta microSD y la interfaz de PC | **[completar enlace]** |
| 2 | Monitor de ECG: recorrido por el teclado y los menús | 11:58 | Medición en vivo, pausa, apagado, todos los submenús, alarma de FC y la interfaz de PC conectada (señal limpia y con ruido) | **[completar enlace]** |
| 3 | Monitor de ECG: insumos y preparación | 2:07 | Electrodos descartables, gel conductor y alcohol | **[completar enlace]** |
| 4 | Monitor de ECG: colocación de los electrodos | 1:19 | Posición de RA (rojo), LA (amarillo) y RL (verde) | **[completar enlace]** |

# Conclusiones {#conclusiones}

Se construyó un monitor de ECG de una derivación completo y funcional que cumple con las pautas de la materia: un sistema multitarea con FreeRTOS y prioridades justificadas, adquisición disparada por hardware con DMA, filtrado digital con CMSIS-DSP, comunicación serie intraplaca (SPI hacia la microSD), display gráfico, teclado, USB con la PC y una interfaz gráfica propia. El equipo midió valores coherentes con una pulsera comercial y con el modelo en PC, usa menos del 2 % de la CPU y no perdió datos en ninguna de sus salidas.

Las principales lecciones fueron:

- **La calidad del contacto de los electrodos es lo que más influye en la señal.** Casi todo el «ruido» observado fue de contacto; con electrodos nuevos y piel preparada la señal es limpia.
- **Un detector debe saber cuándo no informar.** El índice de calidad de señal eliminó las FC falsas, que era el defecto más grave del detector inicial.
- **Separar en tareas las salidas lentas** (pantalla, microSD, USB) hace que ninguna pueda frenar la adquisición.
- **Validar el código en una PC** con registros reales y señales sintéticas permitió ajustar el detector con datos y no a prueba y error.

**Mejoras propuestas:**

1. Placa base propia (baseboard) que integre el AD8232, el teclado y los conectores, y gabinete con ventana para la pantalla, como preveía el anteproyecto.
2. Aislamiento galvánico del USB y alimentación por batería, requisito para cualquier uso con personas fuera del laboratorio.
3. Reloj de tiempo real para fechar los archivos y los eventos.
4. Más derivaciones (por ejemplo con un front-end ADS129x) y una transmisión inalámbrica.
5. Detección de arritmias simples (pausas, extrasístoles) a partir de los R-R y de la plantilla del latido.

#* Referencias

[1] J. Pan and W. J. Tompkins, "A Real-Time QRS Detection Algorithm," *IEEE Trans. Biomed. Eng.*, vol. BME-32, no. 3, pp. 230–236, 1985.

[2] P. S. Hamilton and W. J. Tompkins, "Quantitative Investigation of QRS Detection Rules Using the MIT/BIH Arrhythmia Database," *IEEE Trans. Biomed. Eng.*, vol. BME-33, no. 12, pp. 1157–1165, 1986.

[3] C. Orphanidou et al., "Signal-Quality Indices for the Electrocardiogram and Photoplethysmogram: Derivation and Applications to Wireless Monitoring," *IEEE J. Biomed. Health Inform.*, vol. 19, no. 3, pp. 832–838, 2015.

[4] Q. Li, R. G. Mark and G. D. Clifford, "Robust heart rate estimation from multiple asynchronous noisy sources using signal quality indices and a Kalman filter," *Physiol. Meas.*, vol. 29, no. 1, pp. 15–32, 2008.

[5] Analog Devices, "AD8232 — Single-Lead, Heart Rate Monitor Front End," hoja de datos. [analog.com/AD8232](https://www.analog.com/AD8232)

[6] STMicroelectronics, "RM0390 Reference manual: STM32F446xx advanced Arm-based 32-bit MCUs."

[7] STMicroelectronics, "UM1724 User manual: STM32 Nucleo-64 boards (MB1136)."

[8] STMicroelectronics, "STM32F446xC/E," hoja de datos DS10693.

[9] Arm Ltd., "CMSIS-DSP Software Library." [arm-software.github.io/CMSIS-DSP](https://arm-software.github.io/CMSIS-DSP/)

[10] R. Barry, *Mastering the FreeRTOS Real Time Kernel — A Hands-On Tutorial Guide*. Real Time Engineers Ltd.

[11] FreeRTOS, "Direct to Task Notifications" y "Stream and Message Buffers." [freertos.org](https://www.freertos.org)

[12] ChaN, "FatFs — Generic FAT Filesystem Module." [elm-chan.org/fsw/ff](http://elm-chan.org/fsw/ff/)

[13] SD Association, "SD Specifications Part 1: Physical Layer Simplified Specification."

[14] Ilitek, "ILI9341 — a-Si TFT LCD Single Chip Driver, 240RGBx320 Resolution and 262K color," hoja de datos V1.11.

[15] A. V. Oppenheim and R. W. Schafer, *Discrete-Time Signal Processing*, 3rd ed. Pearson, 2010.

[16] J. G. Webster (Ed.), *Medical Instrumentation: Application and Design*, 4th ed. Wiley, 2010.

[17] P. Kligfield et al., "Recommendations for the Standardization and Interpretation of the Electrocardiogram: Part I," *Circulation*, vol. 115, no. 10, pp. 1306–1324, 2007.

[18] B. Surawicz et al., "AHA/ACCF/HRS Recommendations for the Standardization and Interpretation of the Electrocardiogram: Part III," *Circulation*, vol. 119, no. 10, pp. e235–e240, 2009.

[19] AAMI, *ANSI/AAMI EC13: Cardiac monitors, heart rate meters, and alarms*.

[20] M. Barr, *Embedded C Coding Standard (BARR-C:2018)*. Barr Group, 2018.

[21] D. van Heesch, "Doxygen Manual." [doxygen.nl](https://www.doxygen.nl)

[22] Cátedra de Técnicas Digitales II, UTN FRBA, "Introducción a DSP en Cortex-M," apunte de clase.

[23] Cátedra de Técnicas Digitales II, UTN FRBA, "Usando datos del ADC y el DAC," apunte de clase.

[24] Cátedra de Técnicas Digitales II, UTN FRBA, "Interfaz Analógica Digital y Digital Analógica," apunte de clase.

[25] ControllersTech, tutorial sobre tarjeta SD por SPI con FatFs en STM32. [youtube.com/watch?v=RgQt4quLh4Q](https://www.youtube.com/watch?v=RgQt4quLh4Q)

[26] P. Virtanen et al., "SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python," *Nature Methods*, vol. 17, pp. 261–272, 2020.

[27] STMicroelectronics, "UM1718 User manual: STM32CubeMX for STM32 configuration and initialization C code generation."

[28] P. S. Hamilton, "Open Source ECG Analysis Software Documentation (OSEA)," E.P. Limited, 2002.

[29] DigiKey, NUCLEO-F446RE (497-15882-ND), consultado 12/2026. [digikey.com](https://www.digikey.com/en/products/detail/stmicroelectronics/NUCLEO-F446RE/5347712)

[30] SparkFun, Single Lead Heart Rate Monitor AD8232 (SEN-12650), consultado 12/2026. [sparkfun.com/products/12650](https://www.sparkfun.com/products/12650)

[31] BuyDisplay, 2.4" TFT LCD shield ILI9341, consultado 12/2026. [buydisplay.com](https://www.buydisplay.com/default/arduino-2-4-inch-tft-lcd-touch-shield-li9341-library-for-mega-due-uno)

[32] Adafruit, Membrane 1x4 Keypad (1332), consultado 12/2026. [adafruit.com/product/1332](https://www.adafruit.com/product/1332)

[33] Walmart, electrodos 3M Red Dot 2560, consultado 12/2026. [walmart.com](https://www.walmart.com/c/kp/red-dot-electrodes)

[34] LCSC, STM32F446RET6 (C69336), consultado 12/2026. [lcsc.com](https://www.lcsc.com/product-detail/Microcontrollers-MCU-MPU-SOC_STMicroelectronics-STM32F446RET6_C69336.html)

[35] FrontDeskReview, Contec PM10, consultado 12/2026. [frontdeskreview.com](https://frontdeskreview.com/product/portable-ecg-monitors/contec-pm10/)

[36] Walmart, KardiaMobile 6L, consultado 12/2026. [walmart.com/ip/951877725](https://www.walmart.com/ip/951877725)

[37] eBay, Contec TLC9803, consultado 12/2026. [ebay.com/p/667245372](https://www.ebay.com/p/667245372)

[38] eBay, monitores multiparamétricos Contec CMS8000, consultado 12/2026. [ebay.com](https://www.ebay.com/t/General-Surgery-CO2-Monitor-Parameters-Patient-Monitors/100006/bn_120485736)

[39] MacRumors, Apple Watch buyer's guide, consultado 12/2026. [macrumors.com](https://www.macrumors.com/roundup/apple-watch/)

[40] Dólar Histórico, cotización del dólar Banco Nación, diciembre de 2026. [dolarhistorico.com](https://dolarhistorico.com/dolar-banco-nacion/mes/diciembre-2026)
