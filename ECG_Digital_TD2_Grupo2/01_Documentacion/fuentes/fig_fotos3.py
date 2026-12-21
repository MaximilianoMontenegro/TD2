"""Fotos del equipo para los documentos: pantallas enderezadas y composiciones sobre fondo blanco.

Las pantallas salen de cuadros de los videos (carpeta fotos_video): se corrige la perspectiva
con el panel azul de parámetros, cuya posición en la pantalla de 240 x 320 se conoce.
Las fotos del shield, el prototipo cableado y el gabinete ya procesadas están en fotos_hw
(ver procesamiento_fotos/).
"""
import os, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "procesamiento_fotos"))
from rect_pant import enderezar

FV = os.path.join(AQUI, "fotos_video")
HW = os.path.join(AQUI, "fotos_hw")
FIGS = os.path.join(AQUI, "figs")
GRIS = (51, 51, 51)
FUENTE = "C:/Windows/Fonts/calibri.ttf"


def pantalla(nombre):
    im = cv2.imread(os.path.join(FV, nombre + ".jpg"))
    out, _ = enderezar(im, margen=(3, 3, 3, 3))
    out = cv2.detailEnhance(out, sigma_s=4, sigma_r=0.08)
    out = cv2.copyMakeBorder(out, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=(40, 40, 40))
    return Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB))


PANT = [("monitor", "v2_187", "a) Monitor midiendo"), ("detenida", "v2_217", "b) Medición detenida"),
        ("menu", "v2_300", "c) Menú principal"), ("ganancia", "v2_292", "d) Ganancia"),
        ("filtro", "v2_307", "e) Filtro"), ("grabacion", "v2_382", "f) Grabación SD"),
        ("alarmas", "v2_490", "g) Alarmas de FC"), ("diag", "v2_558", "h) Diagnóstico")]


def grilla(imgs, rotulos, cols, ancho_celda, sep=24, alto_rot=34, tam=26):
    f = ImageFont.truetype(FUENTE, tam)
    hs = [int(im.height * ancho_celda / im.width) for im in imgs]
    filas = (len(imgs) + cols - 1) // cols
    alto_fila = [max(hs[r * cols:(r + 1) * cols]) for r in range(filas)]
    W = cols * ancho_celda + (cols - 1) * sep
    H = sum(alto_fila) + filas * alto_rot + (filas - 1) * sep
    lienzo = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(lienzo)
    y = 0
    for r in range(filas):
        for c in range(cols):
            k = r * cols + c
            if k >= len(imgs):
                break
            im = imgs[k].resize((ancho_celda, hs[k]), Image.LANCZOS)
            x = c * (ancho_celda + sep)
            lienzo.paste(im, (x, y + (alto_fila[r] - hs[k]) // 2))
            if rotulos:
                tw = d.textlength(rotulos[k], font=f)
                d.text((x + (ancho_celda - tw) / 2, y + alto_fila[r] + 4), rotulos[k], fill=GRIS, font=f)
        y += alto_fila[r] + alto_rot + sep
    return lienzo


if __name__ == "__main__":
    ims = []
    for clave, cuadro, rot in PANT:
        im = pantalla(cuadro)
        im.save(os.path.join(FIGS, f"um_{clave}.jpg"), quality=92)
        ims.append(im)
    ims[0].save(os.path.join(FIGS, "monitor_foto.png"))
    grilla(ims, [p[2] for p in PANT], 4, 420).save(os.path.join(FIGS, "pantallas_equipo.png"))

    gab = [Image.open(os.path.join(HW, n + ".png")).convert("RGB")
           for n in ("gab_carcasa_iso", "gab_carcasa_usb", "gab_superior", "gab_base")]
    grilla(gab, ["a) Carcasa: ventana de la pantalla", "b) Abertura de la ficha USB",
                 "c) Vista superior", "d) Base con soportes"], 2, 700).save(os.path.join(FIGS, "gabinete.png"))

    for n in ("equipo_shield_superior.jpg", "equipo_shield_inferior.jpg", "prototipo_modulos_cableados.jpg"):
        Image.open(os.path.join(HW, n)).convert("RGB").save(os.path.join(FIGS, n), quality=92)
    for n in ("shield_layout.png", "shield_3d_cara_cobre.png"):
        im = Image.open(os.path.join(HW, n)).convert("RGB")
        im.thumbnail((1400, 1400))
        im.save(os.path.join(FIGS, n))
    print("ok fotos")
