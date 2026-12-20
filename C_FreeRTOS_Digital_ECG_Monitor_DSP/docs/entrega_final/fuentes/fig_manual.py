from dib import *
from PIL import Image
import os
SEL = "sel"
def rec(n, box):
    return Image.open(os.path.join(SEL, n)).crop(box)
# pantallas individuales para el manual de usuario
pant = {"monitor": ("v2_187.jpg", (10, 0, 450, 478)), "detenida": ("v2_217.jpg", (10, 0, 450, 478)),
        "menu": ("v2_300.jpg", (10, 0, 450, 478)), "ganancia": ("v2_292.jpg", (10, 0, 450, 478)),
        "filtro": ("v2_307.jpg", (10, 0, 450, 478)), "grabacion": ("v2_382.jpg", (10, 0, 450, 478)),
        "alarmas": ("v2_490.jpg", (10, 0, 450, 478)), "diag": ("v2_558.jpg", (90, 0, 530, 478))}
for k, (n, b) in pant.items():
    rec(n, b).save(f"figs/um_{k}.jpg", quality=92)
rec("v1_45.jpg", (0, 0, 478, 760)).save("figs/um_producto.jpg", quality=92)
rec("v1_51.jpg", (0, 150, 478, 700)).save("figs/um_microsd.jpg", quality=92)
print("ok pantallas")

# ============================================================ esquema de conexionado
fig, ax = lienzo(17, 11.6, 11.5)
# Nucleo
caja(ax, 5.4, 0.3, 6.2, 11.0, "", "bla", lw=1.8, titulo="NUCLEO-F446RE (alimentada por el USB del ST-LINK, 5 V)", ttam=10)
def pin(x, y, txt, lado="l", col="#1F3B6E"):
    ax.plot([x], [y], "o", ms=4.5, color=col, zorder=6)
    ax.text(x + (0.15 if lado == "l" else -0.15), y, txt, ha="left" if lado == "l" else "right", va="center", fontsize=7.6, zorder=6)
# CN7 (izquierda)
ax.text(5.6, 10.45, "CN7 (morpho izquierdo)", fontsize=8.2, fontweight="bold", color="#1F3B6E")
cn7 = [("PC0 = A5 / CN7-38  (ADC1_IN10)", 9.9), ("PC10  (CN7-1)", 9.35), ("PC11  (CN7-2)", 8.8), ("PC12  (CN7-3)", 8.25),
       ("+3V3  (p. ej. CN7-16)", 7.7), ("GND  (p. ej. CN7-20)", 7.15)]
for t, y in cn7: pin(5.55, y, t)
# CN10 (derecha)
ax.text(11.4, 10.45, "CN10 (morpho derecho)", fontsize=8.2, fontweight="bold", color="#1F3B6E", ha="right")
cn10 = [("CN10-20  GND", 9.9), ("CN10-22  PB2", 9.35), ("CN10-24  PB1", 8.8), ("CN10-26  PB15", 8.25), ("CN10-28  PB14", 7.7),
        ("CN10-12  PA12 (USB D+)", 6.6), ("CN10-14  PA11 (USB D−)", 6.05), ("CN10-9  GND", 5.5)]
for t, y in cn10: pin(11.45, y, t, lado="r")
# Arduino (shield)
caja(ax, 5.9, 0.6, 5.2, 4.3, "", "out", titulo="Conectores Arduino (shield TFT + microSD)", ttam=8.6)
ard = ["LCD D0–D7: PA9 (D8), PC7 (D9), PA10 (D2), PB3 (D3),", "  PB5 (D4), PB4 (D5), PB10 (D6), PA8 (D7)",
       "LCD RD PA0 (A0), WR PA1 (A1), RS PA4 (A2),", "  CS PB0 (A3), RST PC1 (A4)",
       "SD SCK PA5 (D13), MISO PA6 (D12),", "  MOSI PA7 (D11), CS PB6 (D10)", "Alimentación: 5V, 3V3, GND del conector"]
for k, t in enumerate(ard): ax.text(6.05, 4.15 - k * 0.47, t, fontsize=7.4)
# ST-LINK
# AD8232
caja(ax, 0.2, 6.6, 3.4, 3.9, "", "ana", titulo="Módulo AD8232", ttam=9.5)
ad = [("OUTPUT", 9.9), ("LO+", 9.35), ("LO−", 8.8), ("SDN", 8.25), ("3.3V", 7.7), ("GND", 7.15)]
for t, y in ad:
    pin(3.45, y, t, lado="r", col="#548235")
    linea(ax, [(3.45, y), (5.55, y)], col="#548235", lw=1.3)
caja(ax, 0.35, 6.75, 1.6, 0.95, "Conector 3,5 mm\nRA · LA · RL", "roj", 7.2)
linea(ax, [(1.15, 6.75), (1.15, 5.9)], col="#C00000", lw=1.3)
ax.text(1.15, 5.45, "Cable de 3 derivaciones\nrojo RA · amarillo LA · verde RL", ha="center", fontsize=7.4, color="#C00000")
# Teclado
caja(ax, 13.3, 7.2, 3.5, 3.2, "", "ama", titulo="Teclado de membrana 1×4", ttam=9.2)
kp = [("COMÚN", 9.9), ("tecla 3", 9.35), ("tecla 4", 8.8), ("tecla 1", 8.25), ("tecla 2", 7.7)]
for t, y in kp:
    pin(13.45, y, t, col="#BF8F00")
    linea(ax, [(11.45, y), (13.45, y)], col="#BF8F00", lw=1.3)
ax.text(15.05, 7.35, "(orden real de las pistas)", ha="center", fontsize=7, style="italic")
# USB
caja(ax, 13.3, 4.4, 3.5, 2.5, "", "pc", titulo="Cable USB a la PC", ttam=9.2)
us = [("verde  D+", 6.6, "#2E7D32"), ("blanco  D−", 6.05, "#7F7F7F"), ("negro  GND", 5.5, "#000000")]
for t, y, c in us:
    pin(13.45, y, t, col=c); linea(ax, [(11.45, y), (13.45, y)], col=c, lw=1.3)
ax.text(13.6, 4.75, "rojo VBUS: SIN CONECTAR", fontsize=7.4, color="#C00000", fontweight="bold")
ax.text(8.5, 0.05, "Las teclas usan pull-up interno (apretada = 0 V). LO+/LO− con pull-down interno. Las tensiones de prueba están en el Manual de Reparaciones.",
        ha="center", fontsize=7.6, style="italic")
guardar(fig, "esquema_conexionado.png")
