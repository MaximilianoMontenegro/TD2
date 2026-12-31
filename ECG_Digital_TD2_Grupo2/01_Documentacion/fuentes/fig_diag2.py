from dib import *
from matplotlib.patches import Rectangle, Circle

# ============================================================ cadena analógica AD8232
fig, ax = lienzo(16, 5.0, 11)
ax.text(8, 4.6, "Ganancia total ≈ 1100: 1 mV en la piel → 1,1 V → ≈ 1365 counts del ADC (12 bits, 3,3 V)", ha="center", fontsize=10, style="italic")
bl = [("+IN ← LA\n−IN ← RA", "roj", 1.7), ("Amplificador de\ninstrumentación\nG = 100", "mcu", 2.4), ("Pasa-altos\n≈ 0,5 Hz (quita la\ncontinua de electrodo)", "mcu", 2.4),
      ("Amplificador\noperacional G ≈ 11\npasa-bajos ≈ 40 Hz", "mcu", 2.4), ("OUTPUT\ncentrado en\nVs/2 = 1,65 V", "out", 2.0), ("ADC1 IN10\n(PC0)", "mcu", 1.6)]
x = 0.2
for k, (t, c, w) in enumerate(bl):
    caja(ax, x, 2.3, w, 1.6, t, c, 9.2)
    if k: flecha(ax, (x - 0.45, 3.1), (x, 3.1))
    x += w + 0.45
inf = [("RLD: amplificador de\npierna derecha → RL", 1.9), ("Comparadores leads-off\n→ LO+ (PC10) / LO− (PC11)", 4.75),
       ("REFOUT = Vs/2\n(tierra virtual)", 7.6), ("SDN (PC12, activo bajo)\napagado < 1 µA", 10.45)]
for t, xx in inf:
    caja(ax, xx, 0.3, 2.6, 1.3, t, "ana", 8.6)
guardar(fig, "ad8232_cadena.png")

# ============================================================ flujo de la tarea de pantalla
fig, ax = lienzo(12, 11.2, 7.0)
def p(y, t, col="bla", h=0.9, x=2.2, w=7.6, tam=9):
    caja(ax, x, y, w, h, t, col, tam)
ovalo(ax, 6.0, 10.7, 4.2, 0.7, "Inicio del ciclo (sin fin)", "pc", 9)
p(9.3, "1. Espera un bloque del StreamBuffer (máximo 40 ms)", "rtos")
p(8.0, "Si faltan bloques (índice ≠ esperado): rellena el hueco con el último\nvalor y cuenta disp_gap_count. Copia las 25 muestras al anillo de 2 s.", h=1.0)
p(6.85, "¿Nuevo latido válido? (ecg_beat_seq cambió) → __DMB() → lee la\nposición de la R; queda listo cuando llegó su onda T (+144 muestras)", h=1.0)
p(5.6, "2. Lee los eventos del teclado → ECG_Menu_HandleKey()", "ama")
p(4.4, "3. ¿Cambió la vista del menú? → barra de teclas y lista del menú,\no vuelve a mostrar el trazo al salir del menú", "ama", h=1.0)
rombo(ax, 6.0, 3.15, 5.2, 1.0, "4. ¿Pasó 1 s (250 muestras)?", tam=9)
caja(ax, 0.1, 0.2, 3.8, 1.9, "En PAUSA: deja el\núltimo latido y\nescribe PAUSA", "bla", 8.6)
caja(ax, 4.1, 0.2, 3.8, 1.9, "Latido válido en los\núltimos 3 s: dibuja\n96 + 144 muestras\nalrededor de la R\n(ganancia automática)", "ana", 8.6)
caja(ax, 8.1, 0.2, 3.8, 1.9, "Sin latido válido:\nseñal libre (últimas\n0,96 s) sin cambiar\nla ganancia\n(el panel se actualiza\nen los tres casos)", "out", 8.6)
for y0, y1 in ((10.35, 10.2), (9.3, 9.0), (8.0, 7.85), (6.85, 6.5), (5.6, 5.4)):
    flecha(ax, (6.0, y0), (6.0, y1))
flecha(ax, (6.0, 4.4), (6.0, 3.65))
flecha(ax, (4.5, 2.95), (2.0, 2.1)); flecha(ax, (6.0, 2.65), (6.0, 2.1)); flecha(ax, (7.5, 2.95), (10.0, 2.1))
ax.text(6.25, 2.35, "sí", fontsize=8.5)
linea(ax, [(8.6, 3.15), (11.6, 3.15), (11.6, 9.75), (9.8, 9.75)], col="#7F7F7F", ls="--")
ax.text(11.7, 6.4, "no", fontsize=8.5, color="#555")
guardar(fig, "pantalla_flujo.png")

# ============================================================ flujo del registro en SD
fig, ax = lienzo(12, 9.6, 7.0)
ovalo(ax, 6.0, 9.15, 4.6, 0.7, "Tarea de registro (prioridad 16)", "pc", 9)
rombo(ax, 6.0, 7.95, 6.2, 1.05, "¿GRABAR = SÍ y medición encendida?", tam=9)
caja(ax, 0.2, 5.65, 5.2, 1.45, "Archivo cerrado → f_mount y crea el\nsiguiente ECG_nnnn.CSV (FA_CREATE_NEW)\ncon encabezado. Si falla: reintenta en 2 s", "ana", 8.6)
caja(ax, 6.6, 5.65, 5.2, 1.45, "No se quiere grabar y hay archivo\nabierto → f_close (la tarjeta\nse puede retirar)", "out", 8.6)
flecha(ax, (4.0, 7.65), (2.8, 7.1), "sí", off=(-0.3, 0.1), tam=8.5); flecha(ax, (8.0, 7.65), (9.2, 7.1), "no", off=(0.3, 0.1), tam=8.5)
caja(ax, 1.5, 4.0, 9.0, 1.0, "Espera un bloque de 25 muestras del StreamBuffer (máximo 200 ms)", "rtos", 9)
flecha(ax, (2.8, 5.65), (3.5, 5.0)); flecha(ax, (9.2, 5.65), (8.5, 5.0))
caja(ax, 1.5, 2.35, 9.0, 1.2, "¿Hay un evento nuevo marcado en el menú? → evento = 1 en la primera fila.\nArma 25 filas «muestra,ecg,bpm,rr_ms,qrs_ms,r_mv,sqi,evento» en RAM", "bla", 8.8)
flecha(ax, (6.0, 4.0), (6.0, 3.55))
caja(ax, 1.5, 0.6, 9.0, 1.3, "Un solo f_write por bloque. 5 errores seguidos → cierra, desmonta y\nvuelve a montar (tarjeta retirada). f_sync cada 10 bloques (≈ 1 s):\nun corte de energía pierde como máximo el último segundo", "bla", 8.8)
flecha(ax, (6.0, 2.35), (6.0, 1.9))
linea(ax, [(10.5, 1.25), (11.7, 1.25), (11.7, 9.15), (8.3, 9.15)], col="#7F7F7F", ls="--")
guardar(fig, "logger_flujo.png")

# ============================================================ diagnóstico de fallas
fig, ax = lienzo(16, 12.6, 11)
ovalo(ax, 8, 12.15, 4.6, 0.7, "El equipo no funciona como se espera", "roj", 9.5)
pasos = [
    (10.9, "¿Se enciende la pantalla al conectar el USB del ST-LINK?",
     "LED LD1/LD3 de la Nucleo apagados: probar otro cable/puerto. TP1 (5 V) y TP2 (3,3 V).\nPantalla blanca: shield mal insertado o pin RST (PC1). Regrabar el firmware."),
    (9.0, "¿Aparece la pantalla del monitor con la barra de teclas?",
     "Queda en negro o se congela: Error_Handler o desborde de pila. Depurar con\nSTM32CubeIDE (Live Expressions) y revisar el árbol de reloj (menú DIAGNÓSTICO: RELOJ)."),
    (7.1, "Con electrodos puestos, ¿el estado deja de ser LEAD OFF?",
     "LEAD OFF fijo: cable del AD8232 desconectado, electrodo seco o despegado.\nMedir TP5/TP6 (LO+ / LO−): 0 V = contacto bien, 3,3 V = electrodo suelto."),
    (5.2, "¿Se ve un ECG estable (estado OK, FC con valor)?",
     "RUIDO: electrodos nuevos, piel limpia con alcohol, gel, cables quietos, no hablar\nni moverse. Medir TP4 (OUTPUT): ≈ 1,65 V de reposo. Ver Figura de casos de ruido."),
    (3.3, "¿La microSD graba (REC en el encabezado)?",
     "Sin REC: tarjeta FAT32 (≤ 32 GB por partición), bien insertada, menú GRABACIÓN SD\n= SÍ. DIAGNÓSTICO muestra «SD SIN GRABAR» si no pudo montarla."),
    (1.4, "¿La PC recibe datos por USB (USB en el encabezado)?",
     "Sin USB: revisar D+ (PA12) / D− (PA11) / GND, cable de datos. En el\nAdministrador de dispositivos: interfaz humana (HID), VID 0483 y PID 5750."),
]
for y, preg, sol in pasos:
    rombo(ax, 4.3, y, 7.6, 1.25, preg, tam=8.8)
    caja(ax, 8.9, y - 0.72, 7.0, 1.44, sol, "ama", 8.3)
    flecha(ax, (8.1, y), (8.9, y), "no", off=(0, 0.2), tam=8.5)
for (y0, y1) in ((11.8, 11.53), (10.28, 9.62), (8.38, 7.72), (6.48, 5.82), (4.58, 3.92), (2.68, 2.02)):
    flecha(ax, (4.3, y0), (4.3, y1))
    if y0 < 11.8: ax.text(4.45, (y0 + y1) / 2, "sí", fontsize=8.5)
ax.text(4.45, 0.55, "sí", fontsize=8.5); flecha(ax, (4.3, 0.78), (4.3, 0.35))
ax.text(4.3, 0.12, "Equipo en condiciones", ha="center", fontsize=9.5, fontweight="bold", color="#548235")
guardar(fig, "troubleshooting.png")

# ============================================================ puntos de prueba
fig, ax = lienzo(16, 8.4, 11)
caja(ax, 3.9, 0.4, 7.2, 7.6, "", "bla", lw=1.6, titulo="NUCLEO-F446RE (vista superior, shield retirado)", ttam=10)
caja(ax, 9.2, 6.3, 1.7, 1.1, "ST-LINK\n(USB 5 V)", "pc", 8.4)
caja(ax, 9.2, 3.0, 1.7, 1.7, "STM32\nF446RE", "mcu", 9, neg=True)
caja(ax, 0.3, 3.6, 3.0, 3.0, "", "ana", titulo="Módulo AD8232", ttam=10)
caja(ax, 11.4, 4.2, 4.3, 3.2, "", "out", titulo="Shield TFT + microSD", ttam=10)
caja(ax, 11.4, 0.5, 4.3, 2.8, "", "pc", titulo="USB de datos (CN10 / J8)", ttam=10)
def tp(x, y, n, txt, lado="r"):
    ax.add_patch(Circle((x, y), 0.18, fc="#404040", ec="white", lw=1.2, zorder=8))
    ax.text(x, y, n, ha="center", va="center", fontsize=6.5, color="white", fontweight="bold", zorder=9)
    ax.text(x + (0.3 if lado == "r" else -0.3), y, txt, ha="left" if lado == "r" else "right", va="center", fontsize=8.2, zorder=9)
tp(4.3, 7.3, "1", "TP1  5V (CN7-18): 4,75–5,25 V")
tp(4.3, 6.6, "2", "TP2  3V3 (CN7-16): 3,25–3,35 V")
tp(4.3, 5.9, "3", "TP3  GND (CN7-20): referencia")
tp(0.6, 5.7, "4", "TP4 OUTPUT (PC0/A5)")
ax.text(0.6, 5.3, "reposo ≈ 1,65 V; con ECG\n± 1,5 V alrededor", fontsize=7.8, va="top")
tp(0.6, 4.4, "5", "TP5 LO+ (PC10)")
tp(0.6, 3.95, "6", "TP6 LO− (PC11)")
tp(4.3, 4.9, "7", "TP7 SDN (PC12): 3,3 V = activo")
tp(4.3, 4.2, "8", "TP8 PB6 (CS SD): pulsos al grabar")
tp(4.3, 3.5, "9", "TP9 PA5 (SCK SD): 10,5 MHz en ráfagas")
tp(4.3, 2.8, "10", "TP10 PA1 (WR LCD): ráfagas cada 1 s")
tp(4.3, 2.1, "11", "TP11 teclas PB15/PB14/PB2/PB1: 3,3 V; 0 V apretada")
tp(11.7, 6.4, "12", "TP12 3V3 del shield: 3,3 V")
tp(11.7, 5.6, "13", "TP13 LCD_RST (PC1): 3,3 V")
tp(11.7, 4.8, "14", "TP14 tarjeta insertada y FAT32")
tp(11.7, 2.4, "15", "TP15 PA12 D+ (CN10-12): ≈ 3,3 V sin cable")
tp(11.7, 1.7, "16", "TP16 PA11 D− (CN10-14): ≈ 0 V sin cable")
tp(11.7, 1.0, "17", "TP17 GND de la ficha; VBUS sin conectar")
ax.text(8.0, 0.05, "Valores esperables con el equipo encendido y midiendo. Medir con multímetro respecto de TP3 (GND); las señales con ráfagas requieren osciloscopio.",
        ha="center", fontsize=8, style="italic")
guardar(fig, "test_points.png")
