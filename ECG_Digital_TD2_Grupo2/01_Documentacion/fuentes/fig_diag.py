import numpy as np
from dib import *
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch, Polygon, Arc

# ============================================================ máquina de estados del menú
fig, ax = lienzo(16, 9.2, 11)
def estado(x, y, w, h, nombre, teclas, col="mcu", extra=None):
    caja(ax, x, y, w, h, "", col)
    ax.text(x + w / 2, y + h - 0.25, nombre, ha="center", va="top", fontsize=11, fontweight="bold", color=C[col][1])
    if extra:
        ax.text(x + w / 2, y + h / 2 - 0.05, extra, ha="center", va="center", fontsize=8.6, linespacing=1.25)
    ax.add_patch(Rectangle((x + 0.12, y + 0.12), w - 0.24, 0.42, fc="#404040", ec="none", zorder=3))
    for k, t in enumerate(teclas):
        ax.text(x + 0.12 + (w - 0.24) * (k + 0.5) / 4, y + 0.33, t, ha="center", va="center", fontsize=7.6,
                color="white", fontweight="bold", zorder=4)
estado(0.4, 5.9, 3.6, 2.2, "MONITOR", ["APAGAR", "PAUSA", "PLAY", "MENÚ"], "ana", "latido + panel de parámetros")
estado(0.4, 0.6, 3.6, 2.2, "DETENIDO", ["ENCENDER", "", "", "MENÚ"], "pc", "AD8232 apagado (SDN)\narchivo de la SD cerrado")
estado(5.9, 2.9, 3.6, 3.4, "MENÚ", ["ATRÁS", "SUBIR", "BAJAR", "OK"], "mcu",
       "GANANCIA\nFILTRO\nGRABACIÓN SD\nALARMAS FC\nDIAGNÓSTICO\nVOLVER")
subs = [("GANANCIA", "AUTO · X0.5 · X1 · X2 · X4"), ("FILTRO", "FIR fase lineal · NOTCH + IIR"),
        ("GRABACIÓN SD", "GRABAR SÍ/NO · MARCAR EVENTO"), ("ALARMAS FC", "ACTIVA · FC mín. · FC máx. (±5)"),
        ("DIAGNÓSTICO", "CPU · SQI · reloj · USB · SD · heap")]
for k, (n, d) in enumerate(subs):
    y = 7.6 - k * 1.62
    caja(ax, 11.6, y, 4.1, 1.3, "", "rtos")
    ax.text(13.65, y + 1.08, n, ha="center", va="top", fontsize=10, fontweight="bold", color=C["rtos"][1])
    ax.text(13.65, y + 0.42, d, ha="center", va="center", fontsize=8.4)
    flecha(ax, (9.5, 4.6 + (2 - k) * 0.25), (11.6, y + 0.65), col="#2F5496")
ax.text(10.55, 8.55, "4: OK sobre el ítem", ha="center", fontsize=8.8, color="#2F5496", fontweight="bold")
ax.text(10.55, 0.95, "1: ATRÁS vuelve al MENÚ", ha="center", fontsize=8.8, color="#7030A0", fontweight="bold")
linea(ax, [(11.6, 1.1), (7.7, 1.1), (7.7, 2.9)], col="#7030A0", ls="--")
flecha(ax, (1.6, 5.9), (1.6, 2.8), "1: APAGAR", off=(-0.05, 0.4), tam=8.6)
flecha(ax, (2.8, 2.8), (2.8, 5.9), "1: ENCENDER", off=(0.05, -0.4), tam=8.6)
flecha(ax, (4.0, 7.2), (5.9, 5.6), "4: MENÚ", off=(0.15, 0.25), tam=8.6)
flecha(ax, (4.0, 1.8), (5.9, 3.6), "4: MENÚ", off=(0.15, -0.25), tam=8.6)
flecha(ax, (5.9, 5.1), (4.0, 6.5), "1: ATRÁS / VOLVER", off=(-0.05, -0.2), tam=8.2, col="#2F5496", ls="--")
ax.text(2.2, 8.55, "2: PAUSA congela el trazo · 3: PLAY lo reanuda", ha="center", fontsize=8.4, style="italic")
ax.text(7.7, 6.55, "2 / 3: SUBIR / BAJAR (con repetición)", ha="center", fontsize=8.4, style="italic")
ax.text(2.2, 0.2, "Si estaba DETENIDO, ATRÁS / VOLVER regresa a DETENIDO", ha="center", fontsize=8, style="italic", color="#555")
guardar(fig, "menu_estados.png")

# ============================================================ distribución de la pantalla
fig, ax = lienzo(12.2, 8.6, 7.3)
X0, Y0, S = 0.6, 0.35, 0.025          # 1 px de pantalla = 0.025 unidades
def r(y0, y1, col):                    # y en coordenadas del código (0 = abajo)
    ax.add_patch(Rectangle((X0, Y0 + y0 * S), 240 * S, (y1 - y0) * S, fc=col, ec="none"))
r(0, 12, "#212121"); r(13, 34, "#0B4FA8"); r(34, 169, "#0B4FA8"); r(172, 320, "black")
for c in range(0, 241, 10):
    ax.plot([X0 + c * S] * 2, [Y0 + 172 * S, Y0 + 320 * S], color="#7A1010" if c % 50 else "#C82020", lw=0.5 if c % 50 else 0.9)
for yy in range(172, 321, 10):
    ax.plot([X0, X0 + 240 * S], [Y0 + yy * S] * 2, color="#7A1010" if (yy - 172) % 50 else "#C82020", lw=0.5 if (yy - 172) % 50 else 0.9)
t = np.arange(240)
latido = (8 * np.exp(-((t - 60) / 9) ** 2) + 70 * np.exp(-((t - 96) / 2.2) ** 2) - 12 * np.exp(-((t - 101) / 2) ** 2)
          - 8 * np.exp(-((t - 92) / 2) ** 2) + 18 * np.exp(-((t - 170) / 14) ** 2))
ax.plot(X0 + t * S, Y0 + (215 + latido) * S, color="#30FF30", lw=1.3)
ax.plot([X0, X0 + 240 * S], [Y0 + 33 * S] * 2, color="white", lw=0.8)
ax.plot([X0 + 146 * S] * 2, [Y0 + 35 * S, Y0 + 169 * S], color="white", lw=0.8)
for k, tx in enumerate(["APAGAR", "PAUSA", "PLAY", "MENU"]):
    ax.text(X0 + (30 + 60 * k) * S, Y0 + 6 * S, tx, color="white", fontsize=6.5, ha="center", va="center", family="monospace")
ax.text(X0 + 4 * S, Y0 + 23 * S, "ECG X1  FIR USB", color="white", fontsize=7.2, va="center", family="monospace")
ax.text(X0 + 236 * S, Y0 + 23 * S, "OK", color="#30FF30", fontsize=8, va="center", ha="right", family="monospace", fontweight="bold")
filas = [("FC", "72", "NORMAL", 150), ("RR", "830 MS", "NORMAL", 120), ("QRS", "64 MS", "NORMAL", 95), ("R", "1.52 MV", "NORMAL", 70), ("VAR", "8 %", "REGULAR", 45)]
for n, v, e, yy in filas:
    ax.text(X0 + 4 * S, Y0 + yy * S, n, color="cyan", fontsize=7, va="center", family="monospace")
    ax.text(X0 + 46 * S, Y0 + yy * S, v, color="white", fontsize=7.5 if n != "FC" else 10, va="center", family="monospace")
    ax.text(X0 + 150 * S, Y0 + yy * S, e, color="#30FF30", fontsize=6.8, va="center", family="monospace")
ax.add_patch(Rectangle((X0, Y0), 240 * S, 320 * S, fc="none", ec="#606060", lw=2))
def llave(y0, y1, txt):
    xa = X0 + 240 * S + 0.25
    ax.plot([xa, xa + 0.15, xa + 0.15, xa], [Y0 + y0 * S, Y0 + y0 * S, Y0 + y1 * S, Y0 + y1 * S], color="#333", lw=1)
    ax.text(xa + 0.35, Y0 + (y0 + y1) / 2 * S, txt, va="center", fontsize=8.6, linespacing=1.25)
llave(172, 319, "Gráfico (240 × 148 px)\nun latido: 96 muestras antes\nde la R y 144 después\n1 px = 4 ms · X1 = 100 px/mV\npapel: 40 ms y 200 ms\no la lista del MENÚ")
llave(34, 169, "Panel de parámetros\nFC, RR, QRS, R y VAR,\nrango normal y estado:\nNORMAL / ALTO / BAJO\n\"---\" sin señal confiable")
llave(13, 33, "Encabezado: ganancia, filtro,\nUSB, REC y estado (OK, RUIDO,\nLEAD OFF, APAGADO, FC ALTA/BAJA)")
llave(0, 12, "Teclas: función de 1 a 4")
guardar(fig, "pantalla_layout.png")

# ============================================================ electrodos (esquema)
fig, ax = lienzo(12, 7.6, 7.3)
tor = Polygon([(1.2, 7.3), (2.0, 6.6), (2.3, 4.0), (2.4, 0.4), (7.6, 0.4), (7.7, 4.0), (8.0, 6.6), (8.8, 7.3)],
              closed=True, fc="#F6E3D3", ec="#B08060", lw=1.5)
ax.add_patch(tor)
ax.plot([3.2, 4.6], [6.85, 6.55], color="#B08060", lw=1.2); ax.plot([6.8, 5.4], [6.85, 6.55], color="#B08060", lw=1.2)
ax.text(3.2, 7.05, "clavícula derecha", fontsize=7.5, color="#8A6040", ha="center")
ax.text(6.8, 7.05, "clavícula izquierda", fontsize=7.5, color="#8A6040", ha="center")
ax.add_patch(Ellipse((5.5, 4.6), 1.3, 1.0, angle=-30, fc="#E57373", ec="#B71C1C", lw=1, alpha=0.8))
ax.text(5.5, 4.6, "corazón", fontsize=7.5, ha="center", va="center", color="white")
for (x, y, c, n, d) in ((3.3, 6.0, "#D32F2F", "RA", "rojo"), (6.7, 6.0, "#FBC02D", "LA", "amarillo"), (6.7, 1.3, "#388E3C", "RL", "verde")):
    ax.add_patch(Circle((x, y), 0.34, fc="white", ec="#777", lw=1, zorder=5))
    ax.add_patch(Circle((x, y), 0.16, fc=c, ec="none", zorder=6))
    ax.text(x + (-0.55 if x < 5 else 0.55), y, f"{n}\n({d})", ha="right" if x < 5 else "left", va="center", fontsize=9, fontweight="bold", zorder=6)
flecha(ax, (3.7, 6.0), (6.3, 6.0), col="#1F3B6E", lw=2)
ax.text(5.0, 6.25, "Derivación I = V(LA) − V(RA)", ha="center", fontsize=8.8, color="#1F3B6E", fontweight="bold")
ax.text(5.0, 0.03, "Vista de frente: la derecha del paciente queda a la izquierda del dibujo", ha="center", va="bottom", fontsize=8, style="italic")
caja(ax, 9.3, 3.2, 2.5, 3.2, "", "ana", titulo="AD8232", ttam=10)
ax.text(10.55, 4.8, "IN+  ← LA\nIN−  ← RA\nRLD → RL\n\nOUTPUT → PC0\nLO+ → PC10\nLO− → PC11", ha="center", va="center", fontsize=8.6, family="monospace", linespacing=1.35)
ax.text(10.55, 2.6, "RL no mide: inyecta la\ntensión común invertida\n(rechazo de 50 Hz)", ha="center", va="center", fontsize=8, style="italic")
guardar(fig, "electrodos_esquema.png")

# ============================================================ árbol de reloj
fig, ax = lienzo(16, 6.6, 11)
caja(ax, 0.2, 4.3, 2.6, 1.3, "HSE 8 MHz (bypass)\nMCO del ST-LINK", "ana", 9)
caja(ax, 0.2, 2.5, 2.6, 1.3, "HSI 16 MHz interno\n(respaldo automático)", "ama", 9)
caja(ax, 3.4, 3.4, 1.6, 1.3, "÷M\n8 (HSE)\n16 (HSI)", "mcu", 9)
flecha(ax, (2.8, 4.95), (3.4, 4.3)); flecha(ax, (2.8, 3.15), (3.4, 3.8), ls="--", col="#BF8F00")
caja(ax, 5.6, 3.4, 1.9, 1.3, "×N = 336\nVCO 336 MHz", "mcu", 9)
flecha(ax, (5.0, 4.05), (5.6, 4.05), "1 MHz", off=(0, 0.25), tam=8)
caja(ax, 8.2, 4.5, 1.6, 1.1, "÷P = 4", "mcu", 9.5)
caja(ax, 8.2, 2.3, 1.6, 1.1, "÷Q = 7", "mcu", 9.5)
flecha(ax, (7.5, 4.3), (8.2, 5.05)); flecha(ax, (7.5, 3.8), (8.2, 2.85))
caja(ax, 10.4, 4.5, 2.1, 1.1, "SYSCLK / HCLK\n84 MHz", "rtos", 9.5, neg=True)
flecha(ax, (9.8, 5.05), (10.4, 5.05))
caja(ax, 10.4, 2.3, 2.1, 1.1, "USB OTG FS\n48 MHz", "out", 9.5, neg=True)
flecha(ax, (9.8, 2.85), (10.4, 2.85))
caja(ax, 13.1, 5.2, 2.7, 1.2, "APB1 ÷2 = 42 MHz\ntimers ×2 = 84 MHz\nTIM3 ÷8400 ÷5 = 2 kHz", "bla", 8.6)
caja(ax, 13.1, 3.6, 2.7, 1.3, "APB2 ÷1 = 84 MHz\nSPI1 ÷8 = 10,5 MHz (SD)\nADC ÷4 = 21 MHz", "bla", 8.6)
caja(ax, 13.1, 2.3, 2.7, 1.0, "Cortex-M4F, DWT,\nSysTick 1 kHz (FreeRTOS)", "bla", 8.6)
flecha(ax, (12.5, 5.3), (13.1, 5.8)); flecha(ax, (12.5, 5.0), (13.1, 4.25)); flecha(ax, (12.5, 4.7), (13.1, 2.8))
ax.text(8.0, 1.4, "Si el HSE no arranca, SystemClock_Config() llama a Error_Handler(); ECG_Clock_HandleError() apaga el HSE y\n"
        "configura el mismo árbol desde el HSI (16 ÷ 16 = 1 MHz). Las frecuencias resultantes son idénticas: 84 MHz y 48 MHz.",
        ha="center", va="center", fontsize=8.8, style="italic")
ax.text(8.0, 0.55, "El USB exige 48 MHz ± 0,25 %: por eso la fuente preferida es el cristal del ST-LINK y no el HSI (± 1 %).",
        ha="center", va="center", fontsize=8.8, color="#C00000")
guardar(fig, "reloj.png")

# ============================================================ cronograma
import datetime as dt
fig, ax = plt.subplots(figsize=(7.3, 3.9))
tareas = [
    ("Anteproyecto (entrega 04/05)", "2026-04-01", "2026-05-04", "#7F7F7F"),
    ("Estudio de módulos y hojas de datos", "2026-05-04", "2026-08-21", "#BFBFBF"),
    ("Proyecto CubeMX, FreeRTOS, driver ILI9341", "2026-08-21", "2026-09-05", "#2F5496"),
    ("Adquisición AD8232 + DMA y filtros", "2026-09-05", "2026-09-26", "#2F5496"),
    ("microSD (SPI + FatFs) y registro", "2026-09-26", "2026-10-05", "#C55A11"),
    ("Detector QRS, SQI, modo latido", "2026-09-26", "2026-09-28", "#7030A0"),
    ("Pruebas con electrodos e informe v2", "2026-09-28", "2026-10-06", "#548235"),
    ("Teclado 1×4 y menú", "2026-10-06", "2026-10-20", "#BF8F00"),
    ("USB CDC, reloj HSE e interfaz de PC", "2026-11-23", "2026-12-15", "#C00000"),
    ("Visor de la SD, videos y documentación", "2026-12-13", "2026-12-20", "#548235"),
    ("Cambio de USB CDC a HID", "2026-12-27", "2026-12-31", "#C00000"),
]
for k, (n, a, b, col) in enumerate(tareas[::-1]):
    a = dt.date.fromisoformat(a); b = dt.date.fromisoformat(b)
    ax.barh(k, (b - a).days or 1, left=a, color=col, height=0.6)
ax.set_yticks(range(len(tareas))); ax.set_yticklabels([t[0] for t in tareas[::-1]], fontsize=8)
import matplotlib.dates as md
ax.xaxis.set_major_locator(md.MonthLocator()); MES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, p: MES[md.num2date(v).month - 1]))
ax.tick_params(labelsize=8); ax.grid(axis="x", color="#ddd")
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.set_xlim(dt.date(2026, 3, 25), dt.date(2026, 12, 31))
ax.tick_params(axis="y", length=0)
ax.axvline(dt.date(2026, 5, 4), color="#7F7F7F", ls=":", lw=1)
fig.tight_layout()
guardar(fig, "gantt.png")

# ============================================================ línea de tiempo de 100 ms
fig, ax = plt.subplots(figsize=(7.3, 3.2))
filas = ["DMA (hardware)", "ISR DMA", "Tarea DSP (40)", "Teclado (32)", "Pantalla (24)", "USB (20)", "Registro SD (16)"]
for k, f in enumerate(filas):
    ax.text(-3, k, f, ha="right", va="center", fontsize=8)
ax.barh(0, 100, left=0, color="#E2F0D9", height=0.5); ax.barh(0, 100, left=100, color="#C5E0B4", height=0.5)
ax.text(50, 0, "llena mitad 2 (200 muestras)", ha="center", va="center", fontsize=7.5)
ax.text(150, 0, "llena mitad 1", ha="center", va="center", fontsize=7.5)
for x in (0, 100, 200):
    ax.barh(1, 0.8, left=x, color="#C00000", height=0.5)
for x in (0, 100):
    ax.barh(2, 1.6, left=x + 0.8, color="#7030A0", height=0.5)
    ax.text(x + 3.2, 2, "1,6 ms (peor caso)", va="center", fontsize=7)
for x in range(0, 200, 10):
    ax.barh(3, 0.3, left=x + 2.5, color="#BF8F00", height=0.5)
for x in (0, 100):
    ax.barh(4, 6, left=x + 2.6, color="#2F5496", height=0.5)
    ax.barh(5, 1.2, left=x + 9, color="#C55A11", height=0.5)
    ax.barh(6, 2.5, left=x + 10.5, color="#548235", height=0.5)
ax.text(12, 4, "recibe el bloque; cada 1 s además dibuja trazo y panel", va="center", fontsize=7)
ax.text(16, 6, "f_write de 25 filas; f_sync cada 10 bloques", va="center", fontsize=7)
ax.set_ylim(6.6, -0.6); ax.set_xlim(-55, 205); ax.set_yticks([])
ax.set_xticks([0, 25, 50, 75, 100, 125, 150, 175, 200]); ax.set_xlabel("tiempo [ms]", fontsize=8.5); ax.tick_params(labelsize=8)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.axvline(0, color="#999", lw=0.6, ls=":"); ax.axvline(100, color="#999", lw=0.6, ls=":")
fig.tight_layout()
guardar(fig, "tiempos_100ms.png")

# ============================================================ costos
fig, ax = plt.subplots(figsize=(7.0, 3.0))
items = [("NUCLEO-F446RE", 14.85), ("Kit AD8232 + cable + electrodos", 20.0), ("Shield TFT 2,4\" + microSD", 12.75),
         ("Teclado de membrana 1×4", 2.95), ("Electrodos (bolsa de 50)", 16.49), ("Tarjeta microSD", 10.0),
         ("Cable USB, cables Dupont, cinta", 5.0), ("Shield (placa, percloruro, pines, ficha USB)", 5.0),
         ("Gel conductor y alcohol", 6.0)]
items.sort(key=lambda x: x[1])
ax.barh([n for n, _ in items], [v for _, v in items], color="#7F7F7F", height=0.6)
for k, (n, v) in enumerate(items):
    ax.text(v + 0.3, k, f"{v:.2f}", va="center", fontsize=8)
ax.set_xlabel("USD (precio de referencia por unidad)", fontsize=8.5); ax.tick_params(labelsize=8)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout()
guardar(fig, "costos.png")

fig, ax = plt.subplots(figsize=(7.0, 3.3))
prod = [("Este prototipo\n(materiales)", 93, "#404040"), ("Contec PM10\n(1 deriv., 30 s)", 79, "#A6A6A6"),
        ("KardiaMobile 6L\n(app, 30 s)", 129, "#A6A6A6"), ("Holter Contec\nTLC9803 (3 can.)", 285, "#A6A6A6"),
        ("Monitor multiparam.\nContec CMS8000", 299, "#A6A6A6"), ("Apple Watch S11\n(ECG 30 s)", 399, "#A6A6A6")]
ax.bar(range(len(prod)), [p[1] for p in prod], color=[p[2] for p in prod], width=0.6)
for k, p in enumerate(prod):
    ax.text(k, p[1] + 6, f"{p[1]}", ha="center", fontsize=8.5)
ax.set_xticks(range(len(prod))); ax.set_xticklabels([p[0] for p in prod], fontsize=7.6)
ax.set_ylabel("USD", fontsize=8.5); ax.tick_params(axis="y", labelsize=8)
for s in ("top", "right"): ax.spines[s].set_visible(False)
fig.tight_layout()
guardar(fig, "mercado.png")
