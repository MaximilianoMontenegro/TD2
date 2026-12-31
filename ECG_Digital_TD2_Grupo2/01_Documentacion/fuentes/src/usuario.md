!caratula
!indice 2

# Antes de empezar

Este equipo es un **prototipo educativo** desarrollado en la materia Técnicas Digitales II. **No es un dispositivo médico**: no sirve para diagnosticar ni para decidir tratamientos. Ante cualquier síntoma (dolor de pecho, falta de aire, mareos, palpitaciones) consulte a un médico o llame a emergencias.

Este manual explica cómo usar el **Monitor de ECG digital**, un equipo que muestra la actividad eléctrica del corazón (electrocardiograma) y calcula la frecuencia cardíaca y otros valores del latido. No hace falta tener conocimientos técnicos para usarlo: siga los pasos en orden.

## Qué hace el equipo

- Muestra en pantalla un latido del corazón por segundo, como en el papel de un electrocardiograma.
- Calcula la **frecuencia cardíaca** (latidos por minuto), el **intervalo R-R**, la **duración del QRS**, la **amplitud de la onda R** y la **variabilidad** del ritmo, y avisa si están fuera de lo normal.
- Avisa cuando un electrodo se despegó (**LEAD OFF**) o cuando la señal tiene ruido (**RUIDO**); en esos casos no muestra valores para no confundir.
- Graba toda la sesión en una **tarjeta microSD** para verla después en una computadora.
- Se conecta a una **computadora** por USB para ver el ECG en una pantalla grande.

# El equipo

!figs producto | figs/equipo_shield_superior.jpg ; figs/monitor_foto.png | El Monitor de ECG: equipo armado sobre el shield (izquierda) y pantalla midiendo (derecha). | 14

El equipo puede estar armado con los módulos unidos por cables o sobre una placa de interconexión (shield); se usa exactamente igual.

!tab partes | Partes del equipo. | 2,4.6
| Parte | Para qué sirve |
| Pantalla de 2,4" | Muestra el latido, los valores y los menús |
| Teclado de 4 teclas | Maneja el equipo. La función de cada tecla está escrita en la pantalla, justo encima |
| Cable de electrodos (3 puntas: roja, amarilla y verde) | Toma la señal del pecho a través de electrodos descartables |
| Ranura microSD (en la placa de la pantalla) | Graba las sesiones |
| Conector USB del programador (mini-USB) | Alimentación del equipo (5 V) |
| Ficha USB del equipo (o cable USB de datos en el armado con cables) | Conexión con la computadora para ver el ECG en ella |

## Datos eléctricos y advertencias

!tab electricos | Tensiones de trabajo, consumo y advertencias. | 2.4,2.2,2.6
| Característica | Valor | Comentario |
| Alimentación | 5 V por USB (mini-USB del programador) | Desde una computadora con batería o un cargador portátil (power bank) |
| Consumo | ≈ 150 a 250 mA (≈ 1 W) | Estimado; cualquier puerto USB alcanza (500 mA) |
| Tensión interna | 3,3 V | Generada en la placa |
| Tensión en los electrodos | Menor a 3,3 V, corrientes de microamperes | Solo la de medición del amplificador de ECG |
| Temperatura de uso | 10 a 35 °C, ambiente seco | No mojar; no usar en baño ni al aire libre |
| Tarjeta microSD | Hasta 32 GB en FAT32 | Una hora de registro ocupa unos 25 MB |

**Seguridad eléctrica.** El equipo **no tiene aislamiento eléctrico**. Mientras los electrodos estén colocados en una persona: (1) aliméntelo con un **cargador portátil (power bank)** o con una **notebook funcionando a batería**, **nunca** con la notebook o un cargador enchufados a la red; (2) no lo use en personas con marcapasos o desfibrilador implantado; (3) no toque la placa con las manos mojadas; (4) retire los electrodos antes de conectar o desconectar cables.

# Preparación

## Qué se necesita

!fig insumos | figs/insumos.png | Insumos: gel conductor, electrodos descartables y alcohol. | 15

- **Electrodos descartables nuevos** (3 por sesión). Son de un solo uso: un electrodo usado pierde el gel y produce ruido.
- **Alcohol** y algodón para limpiar la piel.
- **Gel conductor** (opcional, si los electrodos están algo secos).
- Cinta de papel para sujetar los cables.

## Colocación de los electrodos

!figs colocacion | figs/electrodos_esquema.png ; figs/electrodos_foto.png | Posición de los electrodos: esquema (izquierda) y foto real (derecha). | 16.5

1. Siéntese cómodo, con la espalda apoyada.
2. Limpie con alcohol las tres zonas y deje secar.
3. Conecte cada broche del cable a su electrodo **antes** de pegarlo.
4. Pegue el **rojo (RA)** debajo de la clavícula **derecha** del paciente, el **amarillo (LA)** debajo de la clavícula **izquierda** y el **verde (RL)** en la parte baja del abdomen, del lado **izquierdo**.
5. Sujete los cables con cinta dejando un pequeño bucle, para que un tirón no despegue el electrodo.
6. Quédese quieto y sin hablar durante la medición.

Derecha e izquierda son las **del paciente**. Si mira a otra persona de frente, su lado derecho queda a su izquierda.

# Uso del equipo

## Encendido

Conecte el cable mini-USB a un cargador portátil o a una notebook a batería. El equipo arranca solo en la pantalla del monitor y **empieza a medir y a grabar** en la microSD (si hay una tarjeta colocada). Durante los primeros 2 segundos el equipo «aprende» la señal y después de 4 o 5 latidos aparecen los valores.

## La pantalla del monitor

!figs monitor | figs/um_monitor.jpg ; figs/pantalla_layout.png | Pantalla del monitor (izquierda) y qué muestra cada zona (derecha). | 16

De arriba hacia abajo:

- **Gráfico:** el último latido completo, sobre una grilla como la del papel de ECG. Se actualiza una vez por segundo.
- **Panel:** cada valor con su rango normal y su estado: **NORMAL** (verde), **ALTO** o **BAJO** (amarillo). Si la señal no es confiable se muestra «---».
- **Encabezado:** la ganancia, el filtro en uso, **USB** si hay una computadora conectada, **REC** si está grabando y el estado de la señal (ver {tab:estados}).
- **Barra de teclas (abajo de todo):** la función de cada tecla, en el mismo orden que el teclado.

!tab estados | Mensajes del encabezado y qué hacer. | 1.4,3,2.6
| Mensaje | Qué significa | Qué hacer |
| OK | La señal es limpia y los valores son confiables | Nada |
| RUIDO | Hay interferencia o movimiento: los valores se ocultan | Quedarse quieto, no hablar, revisar que los electrodos estén bien pegados |
| LEAD OFF | Un electrodo está despegado o el cable desconectado | Revisar los tres electrodos y el cable |
| APAGADO | La medición está detenida | Pulsar la tecla 1 (ENCENDER) |
| FC BAJA / FC ALTA (titila) | La frecuencia salió del rango de la alarma | Avisar a quien corresponda; ver ALARMAS FC |

## El teclado

!tab teclado | Función de las teclas. | 2.2,1.5,1.5,1.5,1.5
| Pantalla | Tecla 1 | Tecla 2 | Tecla 3 | Tecla 4 |
| Monitor (midiendo) | APAGAR | PAUSA | PLAY | MENÚ |
| Medición detenida | ENCENDER | — | — | MENÚ |
| Menús | ATRÁS | SUBIR | BAJAR | OK |
| Editando un valor | ATRÁS | +5 | −5 | OK |

- **PAUSA** congela el último latido para mirarlo con calma; la medición y la grabación siguen. **PLAY** vuelve a la imagen en vivo.
- **APAGAR** detiene la medición, apaga el amplificador y **cierra el archivo** de la microSD. Úselo siempre antes de retirar la tarjeta.
- En los menús, mantener apretada SUBIR o BAJAR recorre la lista más rápido.

## Medición detenida

!figs detenida | figs/um_detenida.jpg | Pantalla de medición detenida. | 6.5

Al pulsar APAGAR aparece esta pantalla. El renglón TARJETA SD indica **CERRANDO ARCHIVO…** y luego **SE PUEDE RETIRAR**: recién entonces es seguro sacar la tarjeta. La tecla 1 (ENCENDER) vuelve a medir y abre un archivo nuevo.

# Configuración

Desde el monitor, la tecla 4 (**MENÚ**) abre el menú principal. Con SUBIR y BAJAR se elige una opción y con OK se entra. ATRÁS vuelve un nivel. La opción elegida se marca con «*» o con SÍ/NO.

!tab config | Valores de fábrica (se restablecen al desconectar el equipo). | 2.5,4
| Opción | Valor al encender |
| Medición | Encendida |
| Ganancia | AUTO |
| Filtro | FIR FASE LINEAL |
| Grabación SD | SÍ |
| Alarmas FC | Desactivadas; mínima 50 lpm, máxima 120 lpm |

## Menú principal

!figs menu | figs/um_menu.jpg | Menú principal. | 6.5

Opciones: GANANCIA, FILTRO, GRABACIÓN SD, ALARMAS FC, DIAGNÓSTICO y VOLVER (regresa al monitor).

## Ganancia

!figs gan | figs/um_ganancia.jpg | Menú GANANCIA. | 6.5

Define el tamaño del trazo. **AUTO** (recomendado) ajusta el tamaño al latido. **X0.5, X1, X2 y X4** fijan la escala (X1 = 1 mV ocupa 100 píxeles, dos cuadros grandes), útil para comparar amplitudes entre personas.

## Filtro

!figs filt | figs/um_filtro.jpg | Menú FILTRO. | 6.5

- **FIR FASE LINEAL** (recomendado): elimina la interferencia de la red eléctrica sin deformar el latido.
- **NOTCH + IIR**: filtro alternativo, con menos retardo.

Al cambiar de filtro el equipo vuelve a aprender la señal durante 2 segundos.

## Grabación en la microSD

!figs grab | figs/um_grabacion.jpg | Menú GRABACIÓN SD. | 6.5

- **GRABAR SÍ/NO:** activa o detiene la grabación. Cada vez que empieza a grabar crea un archivo nuevo (ECG_0001.CSV, ECG_0002.CSV, …); nunca borra los anteriores.
- **MARCAR EVENTO:** deja una marca en el archivo en ese instante (por ejemplo, «el paciente se sintió mal»). Las marcas se pueden buscar después en la computadora.
- **ARCHIVO / TIEMPO / EVENTOS:** el archivo que se está grabando, los segundos grabados y las marcas hechas. Si dice SIN TARJETA, coloque una microSD.

## Alarmas de frecuencia cardíaca

!figs alarm | figs/um_alarmas.jpg | Menú ALARMAS FC (editando la frecuencia máxima). | 6.5

1. Elija **ACTIVA** y pulse OK para cambiar entre SÍ y NO.
2. Elija **FC MÍNIMA** o **FC MÁXIMA** y pulse OK: el valor queda en edición y las teclas pasan a ser **+5** y **−5**.
3. Ajuste el valor y pulse OK (o ATRÁS) para terminar.

Los límites van de 30 a 220 lpm, con al menos 10 lpm entre mínimo y máximo. Si la frecuencia sale del rango, el encabezado muestra **FC BAJA** o **FC ALTA** titilando. La alarma solo actúa con señal confiable: el ruido nunca la dispara.

## Diagnóstico

!figs diag | figs/um_diag.jpg | Pantalla DIAGNÓSTICO. | 6.5

Muestra el estado interno del equipo; sirve sobre todo al servicio técnico. Los renglones más útiles para el usuario son **CALIDAD (SQI)** (cuanto más cerca de 100, mejor la señal), **USB PC** (CONECTADA si la computadora lo reconoce) y **SD** (el archivo que se graba). **BLOQ. PERDIDOS** debe ser 0.

# Uso con la computadora

## Instalación (una sola vez)

1. Instale **Python 3.10** o posterior desde python.org (marque «Add Python to PATH»).
2. Copie la carpeta `interfaz_usb` del proyecto a la computadora.
3. Abra una terminal en esa carpeta y ejecute: `pip install -r requirements.txt`

## Ver el ECG en vivo

1. Con el equipo encendido por el mini-USB, conecte la **ficha USB del equipo** (o el cable USB de datos, en el armado con cables) a la computadora. Windows lo reconoce solo, sin instalar drivers.
2. Ejecute `python ecg_monitor_usb.py`.
3. En **Equipo** aparece **ECG TD2 UTN FRBA**; pulse **Conectar**. Si no aparece, pulse ↻.
4. **Grabar CSV** guarda lo recibido en la carpeta `registros_pc`. La casilla **Invertir** da vuelta el trazo si los electrodos rojo y amarillo quedaron intercambiados.

!fig guivivo | figs/gui_vivo.png | Interfaz de PC en vivo: ECG de los últimos 5 s con los latidos marcados y el mismo panel que el equipo. | 16

Abajo a la derecha se cuentan las líneas recibidas, con error y los bloques perdidos: los dos últimos deben quedar en 0.

## Ver una sesión grabada en la microSD

1. En el equipo, pulse **APAGAR** y espere SE PUEDE RETIRAR. Retire la tarjeta y colóquela en el lector de la computadora.
2. En la interfaz pulse **Abrir archivo SD…** y elija el archivo ECG_nnnn.CSV.
3. Use **Reproducir**, los saltos de 5 s, la velocidad y la barra de desplazamiento. **Evento** salta a las marcas. En la tendencia de FC de abajo, un clic lleva a ese momento.

!fig guiarch | figs/gui_archivo.png | Revisión de una sesión de la microSD: el resumen de la sesión arriba a la derecha y la tendencia de FC abajo. | 16

## Modo demostración

`python ecg_monitor_usb.py --demo` muestra la interfaz con un registro real, sin necesidad del equipo.

# Recomendaciones de uso y mantenimiento

## Para una buena medición

- Use **siempre electrodos nuevos** y piel limpia. Es lo que más influye en la calidad de la señal.
- No hable, no se mueva y respire tranquilo. Los movimientos y la tensión muscular aparecen como RUIDO.
- Use la computadora a batería y aléjese de cables de la red eléctrica y de cargadores.
- Si aparece LEAD OFF o RUIDO por más de unos segundos, revise los electrodos antes que el equipo.

## Cuidado del equipo

- Guarde el equipo en un lugar seco, sin polvo y lejos del calor. No lo apoye sobre superficies metálicas.
- No doble ni tire del cable de electrodos; enróllelo flojo.
- Limpie el cable con un paño apenas humedecido en alcohol, con el equipo desconectado. No moje la placa.
- La pantalla no se usa como táctil: no la presione.
- Antes de retirar la tarjeta microSD, pulse **APAGAR** y espere SE PUEDE RETIRAR. Haga copia de los archivos en la computadora periódicamente.
- Deseche los electrodos usados con los residuos comunes; no los reutilice.

## Problemas frecuentes

!tab faq | Problemas frecuentes y soluciones. | 2.4,4.2
| Problema | Solución |
| La pantalla no enciende | Revise el cable mini-USB y la fuente. Pruebe otro cable o puerto |
| Siempre LEAD OFF | Revise que los 3 electrodos estén pegados y conectados y que el cable esté enchufado al módulo |
| Mucho RUIDO | Electrodos nuevos, piel limpia, cables sujetos, quedarse quieto, computadora a batería |
| El latido aparece invertido (hacia abajo) | Los electrodos rojo y amarillo están intercambiados |
| No aparece REC | Coloque una microSD en FAT32 y verifique GRABACIÓN SD = SÍ |
| La computadora no encuentra el equipo | Revise el cable entre la ficha USB y la computadora (debe ser de datos, no solo de carga), pulse ↻ en la interfaz y verifique USB PC en DIAGNÓSTICO |
| Los valores muestran «---» | Espere 4 o 5 latidos con señal limpia; si sigue, ver RUIDO |

Si el problema continúa, consulte el **Manual de reparaciones**.

## Videos de ayuda

!tab videos | Videos de ayuda. | 0.5,3.6,1,2.5
| N.º | Video | Duración | Enlace |
| 1 | Equipo, microSD e interfaz de PC | 4:04 | [youtu.be/kh6FAXs7zkY](https://youtu.be/kh6FAXs7zkY) |
| 2 | Recorrido por el teclado y los menús | 11:58 | [youtu.be/25jH-ipq0aA](https://youtu.be/25jH-ipq0aA) |
| 3 | Insumos y preparación | 2:07 | [youtu.be/3hZmCh_mFsk](https://youtu.be/3hZmCh_mFsk) |
| 4 | Colocación de los electrodos | 1:19 | [youtu.be/VBcKKKHl7Q0](https://youtu.be/VBcKKKHl7Q0) |
| 5 | Equipo montado sobre el shield | 0:38 | [youtu.be/kSacya3A-mw](https://youtu.be/kSacya3A-mw) |
| 6 | USB como HID, sin puerto COM | 2:31 | [youtu.be/qqE6gA-ZsUk](https://youtu.be/qqE6gA-ZsUk) |
| 7 | microSD, parte 1: grabación | 2:12 | [youtu.be/vyzX6hb3i48](https://youtu.be/vyzX6hb3i48) |
| 8 | microSD, parte 2: lectura | 2:18 | [youtu.be/9oG5k7-r5pc](https://youtu.be/9oG5k7-r5pc) |
