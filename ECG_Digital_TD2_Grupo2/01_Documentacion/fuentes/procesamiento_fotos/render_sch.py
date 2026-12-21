"""Dibuja un esquemático de KiCad (.kicad_sch) en blanco y negro, sin necesidad de tener KiCad.

Soporta lo que usa el esquemático del shield: símbolos con rectángulos, polilíneas, círculos y pines
(rotación 0, sin espejado), cables, etiquetas globales, marcas de no conexión, uniones y textos.
Uso: python render_sch.py entrada.kicad_sch salida.png
"""
import re
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon

NEGRO, GRIS, RELLENO = "#1A1A1A", "#555555", "#F4F4F4"
FUENTE = "DejaVu Sans"


def parse(s):
    tok = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', s)
    pila = [[]]
    for t in tok:
        if t == "(":
            pila.append([])
        elif t == ")":
            x = pila.pop()
            pila[-1].append(x)
        else:
            pila[-1].append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return pila[0][0]


def hijos(n, clave):
    return [y for y in n if isinstance(y, list) and y and y[0] == clave]


def hijo(n, clave):
    h = hijos(n, clave)
    return h[0] if h else None


def oculto(n):
    if hijo(n, "hide") and hijo(n, "hide")[1] == "yes":
        return True
    ef = hijo(n, "effects")
    return bool(ef and (("hide" in ef) or (hijo(ef, "hide") and hijo(ef, "hide")[1] == "yes")))


def tam_fuente(n, defecto=1.27):
    ef = hijo(n, "effects")
    if ef and hijo(ef, "font") and hijo(hijo(ef, "font"), "size"):
        return float(hijo(hijo(ef, "font"), "size")[1])
    return defecto


def justif(n):
    ef = hijo(n, "effects")
    j = hijo(ef, "justify") if ef else None
    return j[1:] if j else []


def render(entrada, salida, margen=4.0, mm_por_pulgada=25.4 * 1.35, dpi=220):
    """entrada: ruta del .kicad_sch o árbol ya leído con parse()."""
    T = entrada if isinstance(entrada, list) else parse(open(entrada, encoding="utf8").read())
    libs = {sy[1]: sy for sy in hijo(T, "lib_symbols")[1:]}
    elementos = []          # (tipo, datos) en coordenadas del esquema (mm, y hacia abajo)
    xs, ys = [], []

    def ext(x, y):
        xs.append(x); ys.append(y)

    for inst in hijos(T, "symbol"):
        lib = libs[hijo(inst, "lib_id")[1]]
        ax_, ay_ = float(hijo(inst, "at")[1]), float(hijo(inst, "at")[2])
        P = lambda x, y: (ax_ + float(x), ay_ - float(y))
        pn = hijo(lib, "pin_names")
        off_nombre = float(hijo(pn, "offset")[1]) if pn and hijo(pn, "offset") else 0.508
        nombres_ocultos = bool(pn and hijo(pn, "hide"))
        nums = hijo(lib, "pin_numbers")
        numeros_ocultos = bool(nums and hijo(nums, "hide"))
        for unidad in hijos(lib, "symbol"):
            for g in unidad[2:]:
                if not isinstance(g, list):
                    continue
                if g[0] == "rectangle":
                    (x1, y1), (x2, y2) = P(*hijo(g, "start")[1:3]), P(*hijo(g, "end")[1:3])
                    relleno = hijo(hijo(g, "fill"), "type")[1] if hijo(g, "fill") else "none"
                    elementos.append(("rect", (x1, y1, x2, y2, relleno)))
                    ext(x1, y1); ext(x2, y2)
                elif g[0] == "polyline":
                    pts = [P(p[1], p[2]) for p in hijo(g, "pts")[1:]]
                    relleno = hijo(hijo(g, "fill"), "type")[1] if hijo(g, "fill") else "none"
                    elementos.append(("poly", (pts, relleno)))
                elif g[0] == "circle":
                    c = P(*hijo(g, "center")[1:3]); r = float(hijo(g, "radius")[1])
                    relleno = hijo(hijo(g, "fill"), "type")[1] if hijo(g, "fill") else "none"
                    elementos.append(("circ", (c, r, relleno)))
                elif g[0] == "pin":
                    at = hijo(g, "at"); L = float(hijo(g, "length")[1]); ang = int(float(at[3]))
                    x0, y0 = P(at[1], at[2])
                    dx, dy = {0: (1, 0), 180: (-1, 0), 90: (0, -1), 270: (0, 1)}[ang]
                    x1, y1 = x0 + dx * L, y0 + dy * L
                    nombre = hijo(g, "name")[1]; numero = hijo(g, "number")[1]
                    elementos.append(("pin", (x0, y0, x1, y1, dx, dy,
                                              "" if nombres_ocultos or nombre == "~" else nombre,
                                              "" if numeros_ocultos else numero, off_nombre)))
                    ext(x0, y0)
        for pr in hijos(inst, "property"):
            if pr[1] in ("Reference", "Value") and not oculto(pr) and pr[2]:
                at = hijo(pr, "at")
                elementos.append(("texto", (float(at[1]), float(at[2]), pr[2], tam_fuente(pr), justif(pr), pr[1] == "Reference")))

    for w in hijos(T, "wire"):
        pts = [(float(p[1]), float(p[2])) for p in hijo(w, "pts")[1:]]
        elementos.append(("cable", pts))
        for p in pts:
            ext(*p)
    for nc in hijos(T, "no_connect"):
        elementos.append(("nc", (float(hijo(nc, "at")[1]), float(hijo(nc, "at")[2]))))
    for j in hijos(T, "junction"):
        elementos.append(("union", (float(hijo(j, "at")[1]), float(hijo(j, "at")[2]))))
    for gl in hijos(T, "global_label") + hijos(T, "label"):
        at = hijo(gl, "at")
        forma = hijo(gl, "shape")[1] if hijo(gl, "shape") else None
        elementos.append(("etiqueta", (float(at[1]), float(at[2]), int(float(at[3])), gl[1], forma, tam_fuente(gl), gl[0] == "label")))
        ext(float(at[1]), float(at[2]))
    for t in hijos(T, "text"):
        at = hijo(t, "at")
        elementos.append(("texto", (float(at[1]), float(at[2]), t[1], tam_fuente(t), justif(t), False)))
        ext(float(at[1]), float(at[2]))

    # caracteres aproximados para estimar el ancho de los textos
    ancho_txt = lambda txt, h: len(txt) * h * 0.62
    for tipo, d in elementos:
        if tipo == "etiqueta":
            x, y, ang, txt, forma, h, simple = d
            w = ancho_txt(txt, h) + 2 * h
            ext(x + (w if ang == 0 else -w), y)
        elif tipo == "texto":
            x, y, txt, h, j, _ = d
            w = max(ancho_txt(l, h) for l in txt.split("\n"))
            ext(x + (w if "right" not in j else -w), y - h)

    x0, x1 = min(xs) - margen, max(xs) + margen
    y0, y1 = min(ys) - margen, max(ys) + margen
    W = (x1 - x0) / mm_por_pulgada; H = (y1 - y0) / mm_por_pulgada
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.axis("off")
    pt = 72 / mm_por_pulgada          # puntos tipográficos por mm del esquema
    fs = lambda h: h * pt * 1.18
    lw = 0.16 * pt

    for tipo, d in elementos:
        if tipo == "rect":
            xa, ya, xb, yb, rel = d
            ax.add_patch(Rectangle((min(xa, xb), min(ya, yb)), abs(xb - xa), abs(yb - ya),
                                   fc=RELLENO if rel == "background" else (NEGRO if rel == "outline" else "none"),
                                   ec=NEGRO, lw=lw * 1.4, zorder=1))
        elif tipo == "poly":
            pts, rel = d
            if rel in ("outline", "background") and len(pts) > 2:
                ax.add_patch(Polygon(pts, closed=True, fc=NEGRO if rel == "outline" else RELLENO, ec=NEGRO, lw=lw, zorder=3))
            else:
                ax.plot(*zip(*pts), color=NEGRO, lw=lw * 1.6, zorder=3, solid_capstyle="butt")
        elif tipo == "circ":
            c, r, rel = d
            ax.add_patch(Circle(c, r, fc=NEGRO if rel == "outline" else "none", ec=NEGRO, lw=lw, zorder=3))
        elif tipo == "pin":
            xa, ya, xb, yb, dx, dy, nombre, numero, off = d
            ax.plot([xa, xb], [ya, yb], color=NEGRO, lw=lw, zorder=2)
            if nombre:
                if dy == 0:
                    ax.text(xb + dx * off, yb, nombre, ha="left" if dx > 0 else "right", va="center",
                            fontsize=fs(1.27), family=FUENTE, color=NEGRO, zorder=4)
                else:
                    ax.text(xb, yb + dy * off, nombre, ha="center", va="top" if dy > 0 else "bottom",
                            rotation=90, fontsize=fs(1.27), family=FUENTE, color=NEGRO, zorder=4)
            if numero:
                if dy == 0:
                    ax.text((xa + xb) / 2, ya - 0.35, numero, ha="center", va="bottom",
                            fontsize=fs(1.0), family=FUENTE, color=GRIS, zorder=4)
                else:
                    ax.text(xa - 0.35, (ya + yb) / 2, numero, ha="right", va="center", rotation=90,
                            fontsize=fs(1.0), family=FUENTE, color=GRIS, zorder=4)
        elif tipo == "cable":
            ax.plot(*zip(*d), color=NEGRO, lw=lw * 1.2, zorder=2)
        elif tipo == "nc":
            x, y = d; e = 0.6
            ax.plot([x - e, x + e], [y - e, y + e], color=NEGRO, lw=lw, zorder=5)
            ax.plot([x - e, x + e], [y + e, y - e], color=NEGRO, lw=lw, zorder=5)
        elif tipo == "union":
            ax.add_patch(Circle(d, 0.45, fc=NEGRO, ec="none", zorder=5))
        elif tipo == "etiqueta":
            x, y, ang, txt, forma, h, simple = d
            s = 1 if ang == 0 else -1
            w = ancho_txt(txt, h) + 1.2 * h; a = h * 0.75
            if simple:
                ax.text(x, y - 0.3, txt, ha="left" if s > 0 else "right", va="bottom", fontsize=fs(h), family=FUENTE)
                continue
            punta = a if forma in ("input", "bidirectional", "output") else 0
            if forma == "input":          # flecha que entra al punto de conexión
                pts = [(x, y), (x + s * punta, y - a), (x + s * (w + punta), y - a), (x + s * (w + punta), y + a), (x + s * punta, y + a)]
            elif forma == "bidirectional":
                pts = [(x, y), (x + s * punta, y - a), (x + s * (w + punta), y - a), (x + s * (w + 2 * punta), y),
                       (x + s * (w + punta), y + a), (x + s * punta, y + a)]
            else:
                pts = [(x, y - a), (x + s * w, y - a), (x + s * w, y + a), (x, y + a)]
            ax.add_patch(Polygon(pts, closed=True, fc="white", ec=NEGRO, lw=lw, zorder=4))
            ax.text(x + s * (punta + w / 2), y, txt, ha="center", va="center", fontsize=fs(h) * 0.95,
                    family=FUENTE, color=NEGRO, zorder=5)
        elif tipo == "texto":
            x, y, txt, h, j, ref = d
            ha = "right" if "right" in j else ("center" if not j or ("left" not in j and "right" not in j) else "left")
            va = "bottom" if "bottom" in j else ("top" if "top" in j else "center")
            ax.text(x, y, txt, ha=ha, va=va, fontsize=fs(h), family=FUENTE, color=NEGRO,
                    fontweight="bold" if (h > 1.5 or ref) else "normal", zorder=5, linespacing=1.3)

    fig.savefig(salida, dpi=dpi, facecolor="white")
    print("ok", salida, f"{W:.1f} x {H:.1f} in")


if __name__ == "__main__":
    render(sys.argv[1], sys.argv[2])
