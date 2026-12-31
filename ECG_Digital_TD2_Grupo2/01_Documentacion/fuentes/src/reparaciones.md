!caratula
!indice 2

# Introducción

Este manual está dirigido a un técnico que deba diagnosticar o reparar el **Monitor de ECG digital** (proyecto integrador de Técnicas Digitales II, Grupo 2). Describe el funcionamiento de cada módulo, los puntos de prueba con sus valores esperables, un diagrama de diagnóstico y las fallas típicas con su solución. El detalle del diseño está en el Manual de ingeniería y el del código en el Anexo de código.

El equipo está formado por módulos comerciales: la placa **NUCLEO-F446RE**, el módulo **AD8232** (amplificador de ECG), el **shield TFT 2,4" con lector microSD**, un **teclado de membrana 1×4** y la **conexión USB de datos**. Existe en dos montajes eléctricamente equivalentes: los módulos unidos con cables, o montados sobre el **shield de interconexión** (placa propia de una cara que reemplaza los cables). En ambos casos la reparación consiste en identificar el módulo o la conexión con falla y reemplazarlo o rehacerla.

!figs montajes | figs/prototipo_modulos_cableados.jpg ; figs/equipo_shield_superior.jpg | Montaje con módulos cableados (izquierda) y sobre el shield de interconexión (derecha). | 16

# Advertencias de seguridad

**Nunca trabaje sobre el equipo con los electrodos colocados en una persona.** Retire los electrodos antes de medir, soldar o desconectar cables. El equipo no tiene aislamiento galvánico: una falla de la fuente o de la PC podría llegar al paciente a través de los electrodos.

- Trabaje con el equipo alimentado solo por USB (5 V). No conecte fuentes externas a los pines VIN o E5V.
- Para las pruebas con señal use un simulador de ECG o una persona voluntaria con el equipo alimentado por **power bank** o notebook **a batería** (sin cargador conectado a la red).
- Use pulsera antiestática o toque una superficie conectada a tierra antes de manipular las placas: el STM32 y el AD8232 son sensibles a descargas electrostáticas.
- No conecte VBUS (5 V) de la conexión USB de datos: unir los 5 V de la PC con los del ST-LINK puede hacer circular corriente entre ambos puertos.
- Con el soldador, desconecte el equipo de todo puerto USB y no sostenga los módulos con la mano.

# Consumos eléctricos y advertencias eléctricas

El equipo se alimenta con los 5 V del conector USB del ST-LINK (CN1). El regulador de la Nucleo (LD39050, 500 mA) genera los 3,3 V para el microcontrolador, el AD8232 y el shield. Los consumos de la {tab:consumos} son **estimados** a partir de las hojas de datos; para una medición real use un medidor USB en línea.

!tab consumos | Consumo estimado por bloque. | 2.6,1.2,1.2,2.6
| Bloque | Tensión | Corriente | Comentario |
| STM32F446RE a 84 MHz con periféricos | 3,3 V | 20 – 40 mA | Depende de la actividad de la CPU y los periféricos |
| ST-LINK/V2-1 y LEDs de la Nucleo | 5 V / 3,3 V | 30 – 50 mA | Siempre activo cuando se alimenta por CN1 |
| Pantalla TFT (retroiluminación) | 3,3 – 5 V | 50 – 80 mA | La mayor parte del consumo |
| Tarjeta microSD | 3,3 V | 1 – 100 mA | Picos durante la escritura (≈ cada 100 ms) |
| Módulo AD8232 | 3,3 V | ≈ 0,2 mA | < 1 µA en apagado (SDN = 0) |
| Teclado | 3,3 V | < 0,1 mA | Solo con una tecla apretada (pull-up interno) |
| **Total** | **5 V** | **≈ 150 – 250 mA** | **≈ 0,75 – 1,25 W**; un puerto USB 2.0 entrega 500 mA |

Si el consumo medido supera los 400 mA o la placa se calienta, desconecte inmediatamente: hay un cortocircuito (habitualmente un pin doblado, un cable Dupont entre 3,3 V y GND o un puente de estaño en el shield).

# Recomendaciones antes de reparar

1. **Pregunte o reproduzca el síntoma** antes de abrir nada: muchas «fallas» son electrodos usados o mal colocados (ver la sección Fallas típicas).
2. **Mire el menú DIAGNÓSTICO**: indica la fuente de reloj, si la PC reconoce el USB, si la SD graba, la calidad de la señal y los bloques perdidos.
3. **Revise primero las conexiones**: cables Dupont flojos, pines mal enchufados entre la Nucleo, el shield de interconexión y el shield TFT, soldaduras frías y el conector de 3,5 mm del cable de electrodos son las causas más comunes.
4. **Cambie un solo elemento por vez** y vuelva a probar.
5. **Antes de regrabar el firmware**, guarde una copia del proyecto y anote qué versión estaba grabada. El código propio está en los bloques USER CODE y en los módulos `ecg_*.c`: si se regenera con CubeMX, no edite fuera de esos bloques.
6. Saque fotos del cableado o del apilado de placas antes de desconectarlo.

# Herramientas necesarias

!tab herram | Herramientas e insumos. | 2.4,4.2
| Herramienta | Uso |
| Multímetro digital | Tensiones de alimentación, niveles de LO±, SDN, teclas y continuidad de cables |
| Osciloscopio (≥ 20 MHz, 2 canales) | Señal del AD8232, bus de la pantalla, SPI de la microSD |
| PC con STM32CubeIDE 1.19 y el proyecto | Regrabar el firmware y depurar (Live Expressions) |
| Cable mini-USB de datos | Programación y alimentación por el ST-LINK |
| Lector de tarjetas microSD | Verificar y formatear la tarjeta (FAT32) |
| Electrodos nuevos o simulador de ECG | Prueba de la cadena de adquisición |
| Medidor de corriente USB (opcional) | Verificar el consumo |
| Soldador de punta fina, estaño, termocontraíble | Reparar soldaduras del shield, la ficha USB o el cable del teclado |
| Cables Dupont macho-hembra, pinza de punta | Reemplazo de conexiones |
| Pulsera antiestática | Manipulación de las placas |

# Principio de funcionamiento de los módulos

!fig bloques | figs/sistema_bloques.png | Diagrama en bloques del equipo. | 16.5

## Adquisición: electrodos y AD8232

Los tres electrodos (RA rojo, LA amarillo, RL verde) llegan por un conector de 3,5 mm al módulo AD8232. Este amplifica unas 1100 veces la diferencia entre LA y RA, la filtra entre 0,5 y 40 Hz y la entrega en **OUTPUT** centrada en 1,65 V. El electrodo RL recibe del amplificador de pierna derecha (RLD) una tensión que reduce la interferencia de 50 Hz. Las salidas **LO+** y **LO−** pasan a 3,3 V si se desconecta un electrodo, y la entrada **SDN** apaga el módulo cuando está en 0 V.

!fig cadena | figs/ad8232_cadena.png | Cadena analógica del AD8232. | 16

## Procesamiento: NUCLEO-F446RE

El STM32F446RE (84 MHz) muestrea OUTPUT a 2 kHz con su ADC disparado por un timer, promedia de a 8 muestras (250 Hz), filtra la señal, detecta los latidos y calcula los valores. Corre el sistema operativo FreeRTOS con cinco tareas: DSP, teclado, pantalla, USB y registro en la microSD. El ST-LINK de la placa alimenta el conjunto, permite grabar el firmware y entrega el reloj de 8 MHz (si falta, el firmware usa el oscilador interno y el USB puede no funcionar).

## Presentación: pantalla y teclado

La pantalla ILI9341 recibe los datos por un **bus paralelo de 8 bits** (D0–D7 con WR, RS, CS, RD y RST). Se redibuja una vez por segundo y la barra de teclas cada vez que cambia el menú. El teclado de 4 teclas va a GND al apretar; cada tecla tiene *pull-up* interno y se lee cada 10 ms.

## Registro: microSD

El lector microSD del shield se comunica por **SPI1** (SCK PA5, MISO PA6, MOSI PA7, CS PB6). La tarjeta se inicializa a 328 kHz y luego trabaja a 10,5 MHz. Cada 100 ms se escriben 25 filas en el archivo ECG_nnnn.CSV y cada segundo se actualiza el directorio.

## Comunicación: USB

El USB del STM32 (PA11 D−, PA12 D+) funciona como dispositivo HID: en el Administrador de dispositivos aparece dentro de «Dispositivos de interfaz humana», con VID 0483 y PID 5750. No crea un puerto COM; el único COM que se ve es el del ST-LINK. Necesita el reloj exacto de 48 MHz que se obtiene del HSE del ST-LINK. D+ y D− llegan a CN10-12 y CN10-14 por un cable cortado (montaje cableado) o por la ficha USB del shield y su conector J8; VBUS no se conecta.

## Shield de interconexión

Placa de una cara que solo une pines: no tiene componentes activos. Las pistas van por la cara de abajo, con plano de masa. Lleva conectores de paso para el shield TFT, el zócalo del AD8232 (J5), CN7 para LO+, LO− y SDN, y J8 para D+ y D−. Una pista cortada o una soldadura fría produce los mismos síntomas que un cable Dupont suelto: verifique continuidad entre cada pin del zócalo y el pin correspondiente de la Nucleo ({fig:esquema}).

# Esquemático con puntos de prueba

!fig esquema | figs/esquema_conexionado.png | Esquema de conexionado entre los módulos. | 16.5

!fig tps | figs/test_points.png | Ubicación de los puntos de prueba (TP). | 16.5

!tab tptab | Puntos de prueba y valores esperables (equipo encendido y midiendo; referencia TP3 = GND). | 0.6,2.4,1.7,2.4
| TP | Señal / ubicación | Valor esperable | Si no se cumple |
| TP1 | 5V (CN7-18) | 4,75 – 5,25 V | Cable o puerto USB; limitador de corriente de la entrada USB de la Nucleo |
| TP2 | 3V3 (CN7-16) | 3,25 – 3,35 V | Regulador de la Nucleo o cortocircuito en 3,3 V |
| TP3 | GND (CN7-20) | 0 V (referencia) | — |
| TP4 | OUTPUT del AD8232 (PC0 / A5) | Reposo ≈ 1,65 V; con ECG, pulsos de ≈ 1–2 V pico | Fijo en 0 V o 3,3 V: módulo apagado (SDN), saturado o dañado |
| TP5 | LO+ (PC10) | 0 V con LA conectado; 3,3 V con LA suelto | Revisar electrodo LA y cable |
| TP6 | LO− (PC11) | 0 V con RA conectado; 3,3 V con RA suelto | Revisar electrodo RA y cable |
| TP7 | SDN (PC12) | 3,3 V midiendo; 0 V con la medición APAGADA | Si es 0 V midiendo: revisar firmware / pin |
| TP8 | CS de la SD (PB6) | Pulsos a 0 V cada ≈ 100 ms al grabar | Sin pulsos: no hay archivo abierto (ver DIAGNÓSTICO) |
| TP9 | SCK de la SD (PA5) | Ráfagas de 10,5 MHz | Sin ráfagas: tarjeta no inicializada |
| TP10 | WR del LCD (PA1) | Ráfagas cada 1 s (más al usar el menú) | Sin ráfagas: firmware detenido |
| TP11 | Teclas PB15 / PB14 / PB2 / PB1 | 3,3 V sueltas; 0 V apretadas | Siempre 0 V: tecla en corto; siempre 3,3 V: pista cortada o común sin GND |
| TP12 | 3V3 del shield | 3,3 V | Shield mal insertado |
| TP13 | LCD_RST (PC1) | 3,3 V | En 0 V la pantalla queda en blanco |
| TP14 | Tarjeta microSD | Insertada, FAT32 | Formatear o reemplazar |
| TP15 | D+ (PA12, CN10-12) | ≈ 3,3 V sin cable de datos (pull-up interno del STM32) | 0 V: USB no iniciado o pista cortada |
| TP16 | D− (PA11, CN10-14) | ≈ 0 V sin cable de datos | Cerca de 5 V con el cable puesto: ficha cableada al revés (VBUS en D−); desconectar |
| TP17 | GND de la ficha o cable USB | Continuidad con TP3 | Masa de la ficha suelta |

# Diagnóstico de fallas

!fig flujo | figs/troubleshooting.png | Diagrama de flujo de diagnóstico básico. | 16.5

## Procedimientos de verificación

**Prueba rápida de la cadena de adquisición.** Con el equipo midiendo y sin electrodos, el encabezado debe mostrar LEAD OFF y TP5/TP6 deben estar en 3,3 V. Con el equipo a batería, pegue tres electrodos en las muñecas (rojo en la derecha, amarillo y verde en la izquierda) y conecte el cable: LO± deben pasar a 0 V y suele verse un ECG de la derivación I con algo de ruido muscular. Si no hay ningún cambio, la falla está en el cable o en el módulo AD8232.

**Prueba con señal real.** Coloque electrodos nuevos en un voluntario (equipo a batería). En 5 a 10 s debe verse OK con FC entre 50 y 100 lpm y R entre 0,5 y 2 mV. Con osciloscopio, en TP4 se ven los QRS como pulsos de 1 a 2 V sobre 1,65 V.

**Regrabar el firmware.** Abrir el proyecto en STM32CubeIDE, compilar (Debug) y usar Run. El ST-LINK debe reconocerse; si no, actualizar su firmware desde el propio IDE. Después del grabado el equipo arranca solo.

**Depuración.** En Debug, la vista Live Expressions permite ver en vivo `dsp_cycles_max`, `dsp_overrun_count`, `disp_gap_count`, `ecg_sqi_ok`, `sd_fresult`, `sd_write_errors`, `usb_drop_count` y `clk_hse_ok`.

**Preparar una microSD.** Debe tener una partición FAT32. En tarjetas de más de 32 GB, Windows no ofrece FAT32: crear una partición de 32000 MB con `diskpart` (`create partition primary size=32000`, `format fs=fat32 quick`).

# Fallas típicas y su solución

!tab fallas | Fallas típicas. | 2.3,2.3,2.4
| Síntoma | Causa probable | Solución |
| Nada enciende, LED de la Nucleo apagado | Cable mini-USB o puerto sin alimentación | Cambiar cable / puerto; medir TP1 |
| LED encendido, pantalla blanca | Shield mal insertado, RST (PC1) o 3,3 V del shield | Reinsertar el shield alineado; medir TP12 y TP13 |
| Pantalla negra o congelada | Firmware detenido (Error_Handler, desborde de pila) | Reset (botón negro B2); regrabar; depurar con STM32CubeIDE |
| «Basura» o rayas en el trazo | Pin del bus del LCD flojo | Revisar inserción del shield y los pines D0–D7 |
| LEAD OFF permanente | Cable de electrodos desconectado o electrodo despegado/seco | Conectar el jack de 3,5 mm; electrodos nuevos; medir TP5/TP6 |
| LEAD OFF intermitente | Electrodo reutilizado o cable con falso contacto | Electrodos nuevos; probar otro cable de derivaciones |
| RUIDO permanente con buen contacto | Movimiento, tensión muscular, cargador de la notebook a la red | Paciente quieto y relajado; equipo a batería |
| Trazo plano sin LEAD OFF; TP4 fijo en 0 V o 3,3 V | AD8232 apagado (SDN), sin 3,3 V o dañado | Medir TP7 y la alimentación del módulo; reemplazar el módulo |
| ECG invertido | RA y LA intercambiados | Corregir la colocación (rojo derecha, amarillo izquierda) |
| No graba (sin REC; SD SIN GRABAR en DIAGNÓSTICO) | Tarjeta ausente, no FAT32, o GRABAR = NO | Insertar / formatear la tarjeta; GRABACIÓN SD = SÍ |
| Archivos vacíos o cortados | Tarjeta retirada sin APAGAR | Pulsar APAGAR y esperar SE PUEDE RETIRAR antes de sacarla |
| La PC no reconoce el USB | D+/D− invertidos o cortados, cable de solo carga, reloj HSI (DIAGNÓSTICO: RELOJ HSI INTERNO) | Medir TP15 y TP16; verificar continuidad desde la ficha (o el cable) hasta CN10-12 y CN10-14 y probar otro cable; si el reloj es HSI, verificar que el ST-LINK entregue la señal MCO de 8 MHz (ver UM1724) |
| Una tecla no responde o hace otra cosa | Cable del teclado corrido o pista dañada | Verificar el orden COM-3-4-1-2 en CN10-20 a 28; medir TP11 |
| La configuración se pierde al apagar | Comportamiento normal | Se guarda en RAM; se restablece a valores de fábrica |
