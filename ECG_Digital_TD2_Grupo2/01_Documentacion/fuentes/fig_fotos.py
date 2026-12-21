"""Figuras a partir de datos reales y de cuadros de los videos."""
import sys, os
import numpy as np
from PIL import Image, ImageOps, ImageEnhance
from dib import *

DOCS = r"C:/Users/facundo/STM32CubeIDE/workspace_1.19.0/C_FreeRTOS_Digital_ECG_Monitor_DSP/docs"
sys.path.insert(0, DOCS + "/interfaz_usb")
import ecg_monitor_usb as m
SEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sel")

# ---------------------------------------------------------------- ruido
A = m.Registro(DOCS + "/analisis_python/datos/ECG_0003.CSV")
B = m.Registro(DOCS + "/interfaz_usb/registros_pc/ECG_PC_20261215_110245.csv")
casos = [
    (A, 150.0, "a) Señal limpia: electrodos nuevos, piel limpia y gel (ECG_0003, s 150). Estado OK."),
    (A, 46.5, "b) Sin ECG mientras se acomodaban electrodos y cables: solo ruido de contacto y muscular (ECG_0003, s 46). Estado RUIDO."),
    (B, 222.0, "c) Contacto intermitente (típico de un electrodo reutilizado o con poca adhesión): alterna LEAD OFF, franjas rojas (PC, s 222)."),
    (B, 108.0, "d) Electrodo despegado: tras dos latidos la entrada queda abierta y el equipo pasa a LEAD OFF con el trazo en cero (PC, s 108)."),
    (B, 125.0, "e) Artefacto de movimiento: al mover el brazo o presionar un electrodo la línea de base salta y deforma los latidos (PC, s 125)."),
]
fig, axs = plt.subplots(len(casos), 1, figsize=(7.3, 10.6))
for ax, (r, t0, tit) in zip(axs, casos):
    a = int(t0 * 250); b = a + 1500
    t = np.arange(a, b) / 250 - t0
    y = r.ecg[a:b] / 1365.0
    lo = r.lead[a:b] > 0.5
    for k in np.arange(0, 6.01, 0.2):
        ax.axvline(k, color="#F4B6B6", lw=0.6 if abs(k - round(k)) > 1e-6 else 1.0, zorder=0)
    for k in np.arange(-2, 2.01, 0.5):
        ax.axhline(k, color="#F4B6B6", lw=0.6, zorder=0)
    if lo.any():
        ax.fill_between(t, -2, 2, where=lo, color="#FF4040", alpha=0.18, lw=0, step="mid")
    ax.plot(t, y, color="#1F3B6E", lw=0.9)
    ax.set_xlim(0, 6); ax.set_ylim(-1.6, 2.0)
    ax.set_title(tit, fontsize=8.6, loc="left", pad=3)
    ax.tick_params(labelsize=7.5); ax.set_ylabel("mV", fontsize=8)
    for s in ax.spines.values(): s.set_color("#999")
axs[-1].set_xlabel("tiempo [s]   (cuadro grande: 0,2 s × 0,5 mV)", fontsize=8.5)
fig.tight_layout(h_pad=0.9)
guardar(fig, "ruido_casos.png")

# ---------------------------------------------------------------- pantallas del equipo
def recorte(nombre, caja_=None, rot=0, brillo=1.0):
    im = Image.open(os.path.join(SEL, nombre))
    if caja_: im = im.crop(caja_)
    if rot: im = im.rotate(rot, resample=Image.BICUBIC, expand=False, fillcolor=(30, 30, 30))
    if brillo != 1.0: im = ImageEnhance.Brightness(im).enhance(brillo)
    return im

pantallas = [("v2_187.jpg", "a) Monitor: latido, FC 65 lpm, OK"), ("v2_217.jpg", "b) Medición detenida"),
             ("v2_300.jpg", "c) Menú principal"), ("v2_292.jpg", "d) GANANCIA (AUTO, X0.5 … X4)"),
             ("v2_307.jpg", "e) FILTRO (FIR o NOTCH + IIR)"), ("v2_382.jpg", "f) GRABACIÓN SD (ECG_0043, 1 evento)"),
             ("v2_490.jpg", "g) ALARMAS FC (edición de la máxima)"), ("v2_558.jpg", "h) DIAGNÓSTICO (CPU, SQI, reloj, USB)"),
             ("v1_51.jpg", "i) microSD y lector para la PC")]
fig, axs = plt.subplots(3, 3, figsize=(7.3, 8.6))
for ax, (f, t) in zip(axs.flat, pantallas):
    if f == "v2_558.jpg":
        im = recorte(f, (90, 0, 530, 478))
    elif f.startswith("v2"):
        im = recorte(f, (10, 0, 450, 478))
    else:
        im = recorte(f, (0, 150, 478, 700))
    ax.imshow(im); ax.set_title(t, fontsize=8.4, pad=3); ax.axis("off")
fig.tight_layout(w_pad=0.4, h_pad=0.6)
guardar(fig, "pantallas_equipo.png")

# ---------------------------------------------------------------- monitor grande
im = recorte("v2_187.jpg", (0, 0, 470, 478))
fig, ax = plt.subplots(figsize=(4.2, 4.3))
ax.imshow(im); ax.axis("off")
fig.tight_layout(pad=0.1)
guardar(fig, "monitor_foto.png")

# ---------------------------------------------------------------- insumos
ins = [("v3_17.jpg", (120, 0, 640, 478), "a) Gel conductor"), ("v3_62.jpg", (0, 0, 848, 300), "b) Electrodos descartables con broche"),
       ("v3_112.jpg", (0, 0, 520, 478), "c) Alcohol para limpiar la piel")]
fig, axs = plt.subplots(1, 3, figsize=(7.3, 2.5), gridspec_kw=dict(width_ratios=[1.1, 1.9, 1.1]))
for ax, (f, c, t) in zip(axs, ins):
    ax.imshow(recorte(f, c)); ax.set_title(t, fontsize=8.6, pad=3); ax.axis("off")
fig.tight_layout(w_pad=0.3)
guardar(fig, "insumos.png")

# ---------------------------------------------------------------- electrodos (fotos espejadas = vista normal)
pecho = ImageOps.mirror(Image.open(os.path.join(SEL, "v4_6.jpg")).crop((0, 330, 478, 850)))
abd = ImageOps.mirror(Image.open(os.path.join(SEL, "v4_30.jpg")).crop((0, 150, 478, 850)))
fig, axs = plt.subplots(1, 2, figsize=(7.0, 3.9), gridspec_kw=dict(width_ratios=[478 / 520, 478 / 700]))
axs[0].imshow(pecho); axs[1].imshow(abd)
axs[0].annotate("RA (rojo)\nbajo clavícula\nderecha", (118, 140), (150, 330), fontsize=8.5, color="white", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="white", lw=1.5), ha="center",
                bbox=dict(fc="#C00000", ec="none", alpha=0.85, pad=2))
axs[0].annotate("LA (amarillo)\nbajo clavícula\nizquierda", (440, 128), (330, 330), fontsize=8.5, color="black", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="white", lw=1.5), ha="center",
                bbox=dict(fc="#FFD700", ec="none", alpha=0.9, pad=2))
axs[1].annotate("RL (verde)\nreferencia:\nabdomen inferior\nizquierdo", (385, 345), (190, 560), fontsize=8.5, color="white", fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="white", lw=1.5), ha="center",
                bbox=dict(fc="#2E7D32", ec="none", alpha=0.9, pad=2))
axs[0].set_title("a) Electrodos de medida", fontsize=9); axs[1].set_title("b) Electrodo de referencia", fontsize=9)
for ax in axs: ax.axis("off")
fig.tight_layout(w_pad=0.5)
guardar(fig, "electrodos_foto.png")
