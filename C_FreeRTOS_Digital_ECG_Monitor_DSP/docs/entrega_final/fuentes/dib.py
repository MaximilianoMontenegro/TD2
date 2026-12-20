"""Ayudas para dibujar diagramas en bloques con matplotlib."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon, Ellipse
import os

plt.rcParams["font.family"] = "Calibri"
plt.rcParams["font.size"] = 10

C = {
    "mcu": ("#DCE6F5", "#2F5496"),
    "ana": ("#E2F0D9", "#548235"),
    "out": ("#FCE4D6", "#C55A11"),
    "pc":  ("#EDEDED", "#595959"),
    "rtos": ("#E8E0F0", "#7030A0"),
    "ama": ("#FFF2CC", "#BF8F00"),
    "roj": ("#F8D7DA", "#C00000"),
    "bla": ("#FFFFFF", "#404040"),
}
FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figs")
os.makedirs(FIGS, exist_ok=True)


def lienzo(w, h, ancho_in=None):
    ancho_in = ancho_in or w
    fig = plt.figure(figsize=(ancho_in, ancho_in * h / w))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis("off")
    return fig, ax


def caja(ax, x, y, w, h, txt="", col="mcu", tam=10, neg=False, r=0.08, lw=1.4, ha="center", va="center",
         titulo=None, ttam=None, alpha=1.0, z=2, estilo="round"):
    f, e = C[col]
    p = FancyBboxPatch((x, y), w, h, boxstyle=f"{estilo},pad=0,rounding_size={r}" if estilo == "round" else "square,pad=0",
                       fc=f, ec=e, lw=lw, alpha=alpha, zorder=z)
    ax.add_patch(p)
    if titulo:
        ax.text(x + w / 2, y + h - 0.08, titulo, ha="center", va="top", fontsize=ttam or tam + 1,
                fontweight="bold", color=e, zorder=z + 1)
    if txt:
        tx = x + w / 2 if ha == "center" else x + 0.12
        ty = y + h / 2 if va == "center" else y + h - 0.12
        ax.text(tx, ty, txt, ha=ha, va=va, fontsize=tam, fontweight="bold" if neg else "normal",
                zorder=z + 1, linespacing=1.25)
    return (x, y, w, h)


def flecha(ax, p1, p2, txt=None, col="#404040", lw=1.4, tam=8.5, off=(0, 0.12), estilo="-|>", ls="-",
           con="arc3", ha="center", z=4, bg=True):
    a = FancyArrowPatch(p1, p2, arrowstyle=estilo, mutation_scale=12, lw=lw, color=col,
                        linestyle=ls, connectionstyle=con, zorder=z, shrinkA=0, shrinkB=0)
    ax.add_patch(a)
    if txt:
        mx, my = (p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1]
        ax.text(mx, my, txt, ha=ha, va="center", fontsize=tam, color="#202020", zorder=z + 1,
                bbox=dict(fc="white", ec="none", pad=0.6, alpha=0.9) if bg else None)


def linea(ax, pts, col="#404040", lw=1.4, ls="-", flecha_fin=True, z=4):
    xs, ys = zip(*pts)
    ax.plot(xs[:-1] if flecha_fin else xs, ys[:-1] if flecha_fin else ys, color=col, lw=lw, ls=ls, zorder=z,
            solid_capstyle="butt")
    if flecha_fin:
        flecha(ax, pts[-2], pts[-1], col=col, lw=lw, ls=ls, z=z)


def rombo(ax, cx, cy, w, h, txt, col="ama", tam=9):
    f, e = C[col]
    p = Polygon([(cx - w / 2, cy), (cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2)], closed=True,
                fc=f, ec=e, lw=1.4, zorder=2)
    ax.add_patch(p)
    ax.text(cx, cy, txt, ha="center", va="center", fontsize=tam, zorder=3, linespacing=1.15)


def ovalo(ax, cx, cy, w, h, txt, col="pc", tam=9.5, neg=True):
    f, e = C[col]
    ax.add_patch(Ellipse((cx, cy), w, h, fc=f, ec=e, lw=1.4, zorder=2))
    ax.text(cx, cy, txt, ha="center", va="center", fontsize=tam, fontweight="bold" if neg else "normal", zorder=3)


def guardar(fig, nombre, dpi=200):
    ruta = os.path.join(FIGS, nombre)
    fig.savefig(ruta, dpi=dpi, facecolor="white")
    plt.close(fig)
    print("ok", nombre)
    return ruta
