# Resultados {#resultados}

## Funcionamiento general

El equipo final funciona como un sistema completo: al conectar el USB del ST-LINK arranca en el monitor, mide, dibuja un latido por segundo con el panel actualizado, responde al teclado y al menú, graba en la microSD y envía todo a la PC. El montaje sobre el shield se probó con el mismo firmware y se comportó igual: pantalla, teclado, microSD y conexión con la interfaz de PC. El recorrido completo está filmado en los videos del capítulo {sec:videos}. En la demostración del 15/12/2026 el monitor y la interfaz mostraron FC de 65 a 67 lpm, R-R de 896 a 912 ms, QRS de 54 a 60 ms y onda R de 1,2 mV, con estado OK y ritmo REGULAR, sin líneas con error ni bloques perdidos en la recepción ({fig:guivideo}). Después de pasar la comunicación a USB HID se repitió la prueba, el 31/12/2026: en 2 minutos llegaron los 1200 bloques esperados, en 3184 reportes, sin reportes perdidos ni líneas con error ({fig:guidemo}).

!fig guivideo | figs/gui_video.png | Interfaz de PC conectada al equipo durante la demostración del 15/12/2026, todavía por puerto COM (cuadros del video): a) señal limpia, b) ruido de alta frecuencia detectado como RUIDO, c) deriva de línea de base por movimiento, con la FC todavía válida. | 16.5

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

En las pruebas el ruido no produjo valores falsos ({tab:valid}): el índice de calidad (capítulo {sec:detector}) muestra «---» y RUIDO, y la alarma de FC, que solo se evalúa con señal confiable, no se dispara. Lo que sí pasa es que el equipo deja de informar mientras el ruido dure.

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
| USB CDC con la PC (puerto COM virtual) en tiempo real | Modificado | Funcionó con CDC y, a pedido de la cátedra, se pasó a USB HID (sin puerto COM). Protocolo de texto e interfaz gráfica en Python |
| Transmitir las muestras guardadas en la memoria del módulo de pantalla | Cumplido | Registro continuo en la microSD del shield; los archivos se abren en el visor de la interfaz |
| Baseboard para interconectar módulos y reducir ruido | Cumplido | Shield de una cara diseñado en KiCad y fabricado por el grupo; reemplaza el cableado. El ruido observado se debía al contacto de los electrodos y no al cableado |
| Gabinete plástico con ventana y conectores | Diseñado | Gabinete de dos piezas en FreeCAD para impresión 3D; falta la abertura del mini-USB del ST-LINK (sección {sec:gabinete}) |
| Fines educativos, no comerciales | Cumplido | Ver advertencias |

**Agregados no previstos:** un archivo por sesión con marcas de eventos, índice de calidad de señal, alarmas de FC, pantalla de diagnóstico, respaldo del reloj, visor de registros y modo demo en la PC, y validación del detector en PC con el mismo código C.

# Costos y análisis de mercado {#costos}

## Costo de materiales del prototipo

La {tab:bom} lista los materiales del prototipo con precios de referencia de distribuidores internacionales en dólares (consultados en diciembre de 2026). Se usan dólares porque casi todos los componentes son importados y su precio local sigue al tipo de cambio; con el dólar oficial del Banco Nación de diciembre de 2026 (≈ ARS 1655 por USD [40]) el total equivale a unos ARS 154 000, pero en el mercado local los precios suelen ser más altos por impuestos de importación y márgenes de reventa.

!tab bom | Costo de materiales del prototipo (precios unitarios de referencia). | 3,0.6,1.2,2.4
| Componente | Cant. | USD | Fuente / comentario |
| NUCLEO-F446RE (incluye ST-LINK) | 1 | 14,85 | DigiKey [29] |
| Kit AD8232 con cable de 3 derivaciones y electrodos | 1 | 20,00 | Módulo SparkFun USD 24,41 [30]; kits genéricos 17–25 |
| Shield TFT 2,4" ILI9341 con lector microSD | 1 | 12,75 | BuyDisplay [31] |
| Teclado de membrana 1×4 | 1 | 2,95 | Adafruit 1332 [32] |
| Electrodos 3M Red Dot 2560 (bolsa de 50) | 1 | 16,49 | Walmart [33]; rango 9–23 |
| Tarjeta microSD 32 GB | 1 | 10,00 | Estimado |
| Cable USB, cables Dupont, cinta | — | 5,00 | Estimado |
| Shield: placa de fenólico, percloruro, tiras de pines, ficha USB | — | 5,00 | Estimado |
| Gel conductor y alcohol | — | 6,00 | Estimado |
| **Total materiales** |  | **93,04** |  |

!fig costos | figs/costos.png | Distribución del costo de materiales del prototipo. | 13

Los insumos (electrodos y gel) son el **24 %** del costo y se consumen: cada sesión usa 3 electrodos, unos USD 1 por sesión. El costo de los materiales es bajo frente al de las **horas de ingeniería**. Como referencia, si el desarrollo insumió del orden de 400 horas entre los tres integrantes (estimación del grupo) y se valoriza la hora de un ingeniero junior en USD 10, el costo de ingeniería sería de unos USD 4000, más de 40 veces el de los materiales. El gabinete impreso agregaría unos pocos dólares de filamento. En un producto, ese costo se reparte entre todas las unidades fabricadas.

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
| **Este prototipo** | **≈ 93** (materiales) | 1 derivación continua, FC y parámetros del latido, índice de calidad, alarmas, registro ilimitado en microSD y PC. No certificado |

!fig mercado | figs/mercado.png | Precio de referencia de productos comerciales comparados con el costo de materiales del prototipo. | 13

**Conclusiones del análisis:**

- **Como dispositivo médico, el prototipo no es comercializable** sin un rediseño: en Argentina un monitor de ECG requiere registro ante la ANMAT y cumplir normas de seguridad eléctrica (IEC 60601-1) y particulares de monitores (IEC 60601-2-27). El costo de certificación y ensayos supera ampliamente al de los materiales y solo se justifica con volúmenes grandes.
- **En el mercado de consumo** compite con registradores de 1 derivación de USD 80 a 130 ya certificados, con los que no tendría ventaja de precio una vez sumados gabinete, certificación y margen.
- **El nicho realista es educativo y de investigación:** un kit abierto para laboratorios de bioingeniería y electrónica, donde se valora acceder a la señal, al código y al procesamiento. Ahí el costo de unos USD 45 a 95 por equipo es competitivo y no requiere certificación como dispositivo médico, siempre que se use con alimentación aislada y con la advertencia de no diagnosticar.
- La diferencia de este proyecto frente a los kits educativos básicos del AD8232 (que solo entregan la señal analógica) es el sistema completo: procesamiento en tiempo real, detector validado, índice de calidad, registro y software de PC.

# Cronograma {#cronograma}

La {fig:gantt} resume las etapas del proyecto. El desarrollo se concentró entre agosto y diciembre: primero la base (CubeMX, FreeRTOS, pantalla), luego la adquisición y los filtros, la microSD y el detector, y al final el teclado con el menú, el USB con la interfaz de PC y la documentación. El cambio de CDC a HID se hizo en la última semana de diciembre.

!fig gantt | figs/gantt.png | Cronograma real del proyecto. | 16

# Problemas encontrados y soluciones {#problemas}

La {tab:probs} resume los problemas más importantes del desarrollo, agrupados por tema. Varios son errores típicos de los sistemas embebidos.

!tab probs | Principales problemas y soluciones. | 2.4,2.8,2.8
| Problema | Causa | Solución |
| Se perdía la mitad de las muestras | Se procesaba una sola mitad del DMA si llegaban las dos notificaciones juntas | Procesar ambas mitades en orden y contar el evento |
| El programa se colgaba al mostrar números | `sprintf` con `%f` desbordaba la pila | Más pila, control de desborde de FreeRTOS y textos sin `printf` |
| Código y configuración perdidos al regenerar | Código fuera de los bloques USER CODE; «Reset configuration» de CubeMX | Aplicación en módulos propios y bloques USER CODE |
| El USB no enumeraba o la placa no arrancaba | El USB exige 48 MHz ± 0,25 % y en una placa no llegaba el reloj del ST-LINK | HSE de 8 MHz del ST-LINK con respaldo automático a HSI |
| LEAD OFF aleatorio y conflicto en PA5 | LO± flotantes; PA5 compartido entre el LED y el SPI | Pull-down internos; ADC movido a PC0 |
| FC falsa: ondas T contadas, latidos perdidos al respirar, FC con ruido | Umbral simple y sin evaluar la calidad de la señal | Pan-Tompkins + Hamilton-Tompkins con umbral en amplitud, *searchback* e índice de calidad |
| «Basura» en la pantalla | La tarea de pantalla no llegaba a tiempo (HAL bit por bit) | Bus con tablas BSRR, panel con caché y detección de huecos |
| FatFs no reconocía la tarjeta; SD de 64 GB sin FAT32 | Error en la plantilla de `user_diskio.c`; límite de formato de Windows | `USER_status` devuelve el estado real; partición FAT32 de 32 GB |
| Datos corruptos por USB | La función de envío USB no copia el buffer | Doble buffer |
| La PC no detectaba el USB del shield | Huella de la ficha USB con pines cruzados y J8 corrido un paso | Ficha USB hembra cableada a D+, D− y GND; corregir la huella en la versión 2 |
| «Ruido» con el electrodo bien pegado | Electrodos reutilizados: contacto intermitente | Electrodos nuevos, piel limpia y cables sujetos (capítulo {sec:ruido}) |

# Videos de demostración {#videos}

Los siguientes videos muestran el equipo funcionando. El video 5 corresponde al montaje sobre el shield y el resto a la versión con módulos cableados ({tab:videos}). En los videos 1 a 5 la PC se conecta por puerto COM, porque son anteriores al cambio a HID; los videos 6 a 8 son de la versión HID.

!tab videos | Videos del proyecto, publicados en YouTube. | 0.5,2.1,1.0,3.0,2.1
| N.º | Título | Duración | Contenido | Enlace |
| 1 | Monitor de ECG: equipo, microSD e interfaz de PC | 4:04 | Presentación del equipo armado, la tarjeta microSD y la interfaz de PC | [youtu.be/kh6FAXs7zkY](https://youtu.be/kh6FAXs7zkY) |
| 2 | Monitor de ECG: recorrido por el teclado y los menús | 11:58 | Medición en vivo, pausa, apagado, todos los submenús, alarma de FC y la interfaz de PC conectada (señal limpia y con ruido) | [youtu.be/25jH-ipq0aA](https://youtu.be/25jH-ipq0aA) |
| 3 | Monitor de ECG: insumos y preparación | 2:07 | Electrodos descartables, gel conductor y alcohol | [youtu.be/3hZmCh_mFsk](https://youtu.be/3hZmCh_mFsk) |
| 4 | Monitor de ECG: colocación de los electrodos | 1:19 | Posición de RA (rojo), LA (amarillo) y RL (verde) | [youtu.be/VBcKKKHl7Q0](https://youtu.be/VBcKKKHl7Q0) |
| 5 | Monitor de ECG montado sobre el shield | 0:38 | Equipo sobre el shield de interconexión: pantalla, teclado, ficha USB e interfaz de PC recibiendo el ECG | [youtu.be/kSacya3A-mw](https://youtu.be/kSacya3A-mw) |
| 6 | Monitor de ECG: USB como HID, sin puerto COM | 2:31 | Administrador de dispositivos, conexión desde la interfaz de PC y ECG en vivo | [youtu.be/qqE6gA-ZsUk](https://youtu.be/qqE6gA-ZsUk) |
| 7 | Monitor de ECG: microSD, parte 1, grabación | 2:12 | Archivo nuevo, marcas de eventos, retiro de la tarjeta y archivos en la PC | [youtu.be/vyzX6hb3i48](https://youtu.be/vyzX6hb3i48) |
| 8 | Monitor de ECG: microSD, parte 2, lectura | 2:18 | Registro abierto en la interfaz de PC: reproducción, eventos, velocidad y cursor | [youtu.be/9oG5k7-r5pc](https://youtu.be/9oG5k7-r5pc) |

# Conclusiones {#conclusiones}

Se construyó un monitor de ECG de una derivación completo y funcional, primero con módulos cableados y luego sobre un shield propio, que cumple con las pautas de la materia: un sistema multitarea con FreeRTOS y prioridades justificadas, adquisición disparada por hardware con DMA, filtrado digital con CMSIS-DSP, comunicación serie intraplaca (SPI hacia la microSD), display gráfico, teclado, USB con la PC y una interfaz gráfica propia. El equipo midió valores coherentes con una pulsera comercial y con el modelo en PC, usa menos del 2 % de la CPU y no perdió datos en ninguna de sus salidas.

Las principales lecciones fueron:

- **La calidad del contacto de los electrodos es lo que más influye en la señal.** Casi todo el «ruido» observado fue de contacto; con electrodos nuevos y piel preparada la señal es limpia.
- **Un detector debe saber cuándo no informar.** El índice de calidad de señal eliminó las FC falsas, que era el defecto más grave del detector inicial.
- **Separar en tareas las salidas lentas** (pantalla, microSD, USB) hace que ninguna pueda frenar la adquisición.
- **Validar el código en una PC** con registros reales y señales sintéticas permitió ajustar el detector con datos y no a prueba y error.

**Mejoras propuestas:**

1. Segunda versión del shield: huella USB corregida, J8 alineado con CN10, conector del teclado, protección ESD en D+/D− y máscara antisoldante; abertura para el mini-USB en el gabinete e impresión.
2. Aislamiento galvánico del USB y alimentación por batería, requisito para cualquier uso con personas fuera del laboratorio. Con un cristal de 8 MHz propio el equipo podría funcionar con un solo cable.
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

[41] USB Implementers Forum, "Device Class Definition for Human Interface Devices (HID)," versión 1.11, 2001. [usb.org/hid](https://www.usb.org/hid)
