"""Esquemático del shield para los documentos.

Parte del archivo de KiCad tal como se recibió y completa en el dibujo las conexiones que faltaban,
según el PCB fabricado (ECG_Shield_v1.kicad_pcb):
  - J7 (ficha USB): cables a E5V, D+ (USB_DP), D- (USB_DM) y GND; malla a GND.
  - C1 y C2 entre E5V y GND (C2 es electrolítico de 10 uF en la placa armada).
  - J6 (CN7) con los 6 pines de la huella: el pin 6 es E5V y el 5 (VDD) queda sin conexión.
  - J8 (CN10-12 y CN10-14), que estaba en el PCB pero no en el esquemático.
  - Nota de anchos de pista actualizada según el PCB.
Uso: python esquematico_shield.py entrada.kicad_sch salida.png
"""
import sys
from render_sch import parse, render, hijo, hijos


def at(n):
    return hijo(n, "at")


def mover(n, x, y, ang=None):
    a = at(n); a[1], a[2] = f"{x}", f"{y}"
    if ang is not None:
        a[3] = f"{ang}"


def cable(*pts):
    return ["wire", ["pts"] + [["xy", f"{x}", f"{y}"] for x, y in pts]]


def union(x, y):
    return ["junction", ["at", f"{x}", f"{y}"]]


def nc(x, y):
    return ["no_connect", ["at", f"{x}", f"{y}"]]


def etiqueta(txt, x, y, ang, forma="bidirectional"):
    return ["global_label", txt, ["shape", forma], ["at", f"{x}", f"{y}", f"{ang}"]]


def pin(num, nombre, y):
    return ["pin", "passive", "line", ["at", "-5.08", f"{y}", "0"], ["length", "5.08"], ["name", nombre], ["number", num]]


def corregir(T):
    libs = hijo(T, "lib_symbols")
    # J6: CN7 con 6 pines
    cn7 = [s for s in libs[1:] if s[1] == "Local:Nucleo_CN7_morpho"][0]
    for u in hijos(cn7, "symbol"):
        for r in hijos(u, "rectangle"):
            hijo(r, "end")[2] = "-15.24"
        if hijos(u, "pin"):
            u += [pin("5", "CN7-5_VDD", -10.16), pin("6", "CN7-6_E5V", -12.7)]
    # J8: nuevo símbolo de 2 pines
    libs.append(["symbol", "Local:Nucleo_CN10_1x02", ["pin_names", ["offset", "1.016"]],
                 ["symbol", "J8_0_1", ["rectangle", ["start", "0", "2.54"], ["end", "22.86", "-5.08"], ["fill", ["type", "background"]]]],
                 ["symbol", "J8_1_1", pin("1", "CN10-12_PA12_D+", 0), pin("2", "CN10-14_PA11_D-", -2.54)]])
    inst = {hijo(s, "property")[2]: s for s in hijos(T, "symbol")}
    for s in hijos(T, "symbol"):
        ref = [p[2] for p in hijos(s, "property") if p[1] == "Reference"][0]
        inst[ref] = s
        if ref == "J6":
            for p in hijos(s, "property"):
                if p[1] == "Value":
                    p[2] = "Nucleo morpho CN7 pines 1-6"; mover(p, 156.21, 150.09)
        if ref == "C2":
            for p in hijos(s, "property"):
                if p[1] == "Value":
                    p[2] = "10uF"
    T.append(["symbol", ["lib_id", "Local:Nucleo_CN10_1x02"], ["at", "226.06", "133.35", "0"],
              ["property", "Reference", "J8", ["at", "226.06", "129.54", "0"], ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left"]]],
              ["property", "Value", "Nucleo morpho CN10 pines 12 y 14", ["at", "226.06", "142.24", "0"], ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left"]]]])
    # etiquetas: se reubican las del sector USB y se quitan las que no tenían a dónde conectarse
    nuevas = []
    for g in hijos(T, "global_label"):
        x, y = float(at(g)[1]), float(at(g)[2])
        if g[1] in ("USB_DP", "USB_DM") and x >= 240:
            T.remove(g); continue
        if g[1] == "E5V" and x < 200:
            mover(g, 151.13, 146.05, 180)
        elif g[1] == "E5V":
            mover(g, 238.76, 93.98)
        elif g[1] == "USB_DP":
            mover(g, 205.74, 99.06)
        elif g[1] == "USB_DM":
            mover(g, 205.74, 101.6)
        elif g[1] == "GND" and x > 200:
            mover(g, 238.76, 111.76)
    nuevas += [etiqueta("USB_DP", 220.98, 133.35, 180), etiqueta("USB_DM", 220.98, 135.89, 180)]
    nuevas += [cable((203.2, 93.98), (238.76, 93.98)), cable((220.98, 93.98), (220.98, 96.52)), cable((231.14, 93.98), (231.14, 96.52)),
               cable((203.2, 99.06), (205.74, 99.06)), cable((203.2, 101.6), (205.74, 101.6)),
               cable((195.58, 109.22), (195.58, 111.76), (238.76, 111.76)), cable((193.04, 109.22), (193.04, 111.76), (195.58, 111.76)),
               cable((220.98, 104.14), (220.98, 111.76)), cable((231.14, 104.14), (231.14, 111.76)),
               union(220.98, 93.98), union(231.14, 93.98), union(195.58, 111.76), union(220.98, 111.76), union(231.14, 111.76),
               nc(151.13, 143.51)]
    T += nuevas
    for t in hijos(T, "text"):
        if t[1].startswith("Pistas PCB"):
            t[1] = "Pistas PCB (una sola capa, B.Cu): +3V3 y E5V = 1,5 mm / D+ y D- = 0,8 mm / resto = 0,7 mm / GND = plano de masa"
    return T


if __name__ == "__main__":
    T = parse(open(sys.argv[1], encoding="utf8").read())
    render(corregir(T), sys.argv[2], dpi=450)
