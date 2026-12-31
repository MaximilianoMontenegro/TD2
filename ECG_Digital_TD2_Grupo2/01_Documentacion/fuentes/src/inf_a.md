!caratula
!indice 2

#* Resumen

Este informe describe el diseño, la implementación y las pruebas de un **monitor de electrocardiograma (ECG) digital de una derivación** desarrollado como proyecto integrador de Técnicas Digitales II. El equipo adquiere la señal cardíaca con tres electrodos y el módulo analógico AD8232, la digitaliza con el ADC del microcontrolador STM32F446RE (placa NUCLEO-F446RE) y la procesa en tiempo real bajo **FreeRTOS** con filtros digitales de la biblioteca **CMSIS-DSP**. Un detector de complejos QRS basado en Pan-Tompkins y Hamilton-Tompkins calcula la frecuencia cardíaca (FC), el intervalo R-R, la duración del QRS, la amplitud de la onda R y la variabilidad del ritmo, y un **índice de calidad de señal (SQI)** decide si esos valores son confiables antes de mostrarlos.

La información se presenta en una pantalla TFT de 2,4" (ILI9341) en «modo latido», se maneja con un **teclado de membrana de 4 teclas y un menú** (ganancia, filtro, grabación, alarmas y diagnóstico), se graba en una **tarjeta microSD** (un archivo CSV por sesión) y se envía a una PC por **USB HID**, donde una **interfaz gráfica en Python** muestra el ECG en vivo y permite revisar los registros de la tarjeta.

El hardware se armó en dos etapas con el mismo firmware: primero con los **módulos interconectados por cables** y después sobre un **shield de interconexión** (PCB de una cara diseñada en KiCad y fabricada por el grupo) que reemplaza el cableado. Se diseñó además un **gabinete** en CAD para impresión 3D.

En las pruebas con electrodos nuevos el equipo midió FC de 68 a 87 lpm, QRS de 49 a 72 ms y onda R de 1,34 a 1,77 mV, coincidió con una pulsera comercial dentro de pocos latidos por minuto y usó como máximo el 1,6 % de la CPU, sin pérdida de datos. El informe incluye además el cumplimiento del anteproyecto, un análisis de costos y de mercado, los problemas encontrados, los enlaces a los videos demostrativos y, en documentos aparte, el anexo de código y los manuales de ingeniería, de reparaciones y de usuario.

**Advertencia:** este equipo es un prototipo educativo. No es un dispositivo médico, no está aislado eléctricamente de la PC y no debe usarse para diagnosticar ni para tomar decisiones sobre la salud de una persona.

# Introducción {#intro}

## Objetivo

Diseñar y construir un electrocardiógrafo digital portátil de una derivación que muestre en tiempo real la señal y los parámetros principales del ritmo cardíaco, cumpliendo las pautas de la materia: sistema multitarea con FreeRTOS y prioridades, acondicionamiento y procesamiento de una variable analógica, al menos una comunicación serie intraplaca, display gráfico, comunicación USB y filtrado digital.

## Alcance

El proyecto abarca la adquisición (AD8232 + ADC + DMA), el procesamiento (filtros y detector de latidos), la presentación (pantalla, teclado y menú), el registro (microSD), la comunicación con la PC (USB HID e interfaz gráfica), un shield que interconecta los módulos y el diseño del gabinete. El equipo se probó en voluntarios del grupo, en reposo y sentados.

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

En el anteproyecto y en este informe el electrodo de referencia se llama RL. Algunos comentarios del código lo llaman «LL» por su posición en el abdomen izquierdo; es el mismo electrodo: el verde, conectado a la salida RLD.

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

## Montaje: módulos cableados y shield {#montaje}

El equipo se armó en dos versiones eléctricamente equivalentes, con el mismo firmware y la misma asignación de pines ({fig:montajes}):

- **Módulos interconectados:** el shield TFT enchufado sobre la Nucleo y el AD8232, el teclado y el USB unidos con cables a los conectores morpho. Con esta versión se desarrolló y validó todo el sistema.
- **Shield de interconexión:** una placa propia de 100 × 100 mm que se ubica entre la Nucleo (abajo) y el shield TFT (arriba). Lleva el zócalo del AD8232, conectores de paso para la pantalla y la ficha USB, y reemplaza los cables por pistas: el conjunto queda firme y se arma siempre igual.

!figs montajes | figs/prototipo_modulos_cableados.jpg ; figs/equipo_shield_superior.jpg | Las dos versiones del equipo: módulos interconectados con cables (izquierda) y montaje sobre el shield (derecha). | 16.5

El shield se diseñó en KiCad ({fig:shieldsch}) como placa de **una cara**: todas las pistas van por la cara inferior (1,5 mm las de alimentación, 0,8 mm D+ y D− y 0,7 mm el resto) y el cobre libre forma un plano de masa. Se fabricó en forma artesanal sobre una placa de fenólico. Los conectores tipo Arduino pasan la pantalla a la Nucleo sin cambios; CN7 y J8 se sueldan directamente sobre los pines macho de los conectores morpho CN7 y CN10 de la Nucleo ({fig:shield}, {tab:shieldcon}).

!fig shieldsch | figs/shield_esquematico.png | Esquemático del shield de interconexión. | 16.5

!tab shieldcon | Conectores del shield. | 1.3,2.2,3.1
| Conector | Función | Conexión |
| CN5, CN6, CN8, CN9 | Conectores tipo Arduino de paso | La pantalla y la microSD llegan a la Nucleo sin cambios; CN8-6 (A5 = PC0) recibe la salida del AD8232 y CN6 aporta los 3,3 V |
| J5 (1×6) | Zócalo del módulo AD8232 | GND, 3V3, OUTPUT → PC0, LO− → PC11, LO+ → PC10, SDN → PC12 |
| CN7 (2×3) | Morpho izquierdo | PC10, PC11, PC12 y E5V (pin 6) |
| J8 (1×2) | Morpho derecho | PA12 (D+, CN10-12) y PA11 (D−, CN10-14) |
| J7, C1, C2 | Ficha USB | D+, D− y GND hacia la PC ({sec:usbpc}); VBUS a E5V con C1 (100 nF) y C2 (10 µF) |

!figs shield | figs/shield_layout.png ; figs/shield_3d_cara_cobre.png ; figs/equipo_shield_inferior.jpg | Shield de interconexión: pistas y conectores vistos desde arriba (dibujo a partir del archivo de KiCad), vista 3D de la cara de cobre con el plano de masa, y placa armada vista desde abajo con la Nucleo enchufada. | 16.5

## Conexión USB a la PC {#usbpc}

El USB OTG FS del STM32 usa **PA11 (D−)** y **PA12 (D+)**, que en la Nucleo no tienen conector: el único USB de la placa es el del ST-LINK. Por eso el equipo usa dos cables:

- **Mini-USB del ST-LINK:** alimenta el conjunto con 5 V, permite grabar el firmware y entrega el reloj de 8 MHz del que se obtienen los 48 MHz del USB ({sec:reloj}).
- **USB de datos del STM32:** solo D+, D− y GND. En la versión cableada es un cable USB cortado (verde D+ a CN10-12, blanco D− a CN10-14, negro GND a CN10-9); en el shield, una ficha USB hembra unida a PA12 y PA11 a través de J8.

Los 5 V de la PC (VBUS) quedan **sin conectar**: la placa ya se alimenta por el ST-LINK y unir dos fuentes de 5 V podría hacer circular corriente entre la PC y la placa. El firmware no usa la detección de VBUS (PA9 es la línea D0 de la pantalla) y reconoce la conexión por el estado del protocolo USB. Alimentar todo por la ficha de datos no es conveniente en esta placa: habría que llevar los 5 V a la entrada E5V y cambiar el puente JP5, y aun así el ST-LINK debería seguir conectado porque es la fuente del reloj (la Nucleo no trae montado un cristal HSE propio).

**Error de la primera versión del shield.** La huella de la ficha USB tipo B tenía los pines intercambiados de a pares: los 5 V de la PC llegaban a D− (se midieron 4,8 V en PA11) y la masa a D+, y la PC no detectaba el equipo. Además J8 quedó corrido un paso respecto de CN10. El STM32 no se dañó: sin el cable, PA12 mostraba los 3,3 V de su resistencia de *pull-up*. Se reemplazó la ficha por una USB hembra cableada solo a D+, D− y GND, y el equipo funcionó. En una segunda versión hay que corregir la huella y la posición de J8 y quitar la conexión de VBUS a E5V.

## Gabinete {#gabinete}

Se diseñó un gabinete de dos piezas en FreeCAD, alrededor del contorno del shield importado de KiCad, y se exportó a STL para impresión 3D ({fig:gabinete}). La **base** (130 × 120 mm) tiene tres columnas de 12 mm para apoyar la Nucleo y dos guías para la carcasa. La **carcasa** (130 × 120 × 45 mm) se atornilla a la base en las cuatro esquinas y tiene:

- una ventana biselada de 60 × 43 mm sobre la pantalla;
- un rebaje de 71 × 22 × 1,2 mm para pegar el teclado de membrana, con una ranura para su cable plano hacia CN10;
- una abertura de 30 × 15 mm en la pared trasera para la ficha USB;
- un orificio de 5 mm en el lateral, frente al conector del cable de electrodos del AD8232;
- el texto «ECG Grupo 2» grabado en la tapa.

El modelo no tiene abertura para el mini-USB del ST-LINK, que alimenta el equipo y le entrega el reloj: hay que agregarla antes de imprimirlo.

!fig gabinete | figs/gabinete.png | Diseño del gabinete en FreeCAD. | 13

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
| USB D− / D+ | PA11 / PA12 (CN10-14 / 12) | USB OTG FS (AF10) | Comunicación con la PC (HID) |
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
| USB_OTG_FS | Device only, clase Custom HID, VID 0483 / PID 5750, producto «ECG TD2 UTN FRBA» | Reportes de 64 bytes cada 1 ms como máximo; funciona con el driver HID del sistema operativo |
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
