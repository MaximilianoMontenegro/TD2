"""Dibuja el layout del shield a partir del .kicad_pcb (vista superior, como KiCad), sobre fondo blanco.
Uso: python render_pcb.py entrada.kicad_pcb salida.png"""
import re, sys, math
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch, Polygon
def tok(s):
    return re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', s)
def parse(ts):
    st=[[]]
    for t in ts:
        if t=="(": st.append([])
        elif t==")": x=st.pop(); st[-1].append(x)
        else: st[-1].append(t.strip('"') if t.startswith('"') else t)
    return st[0][0]
def hijos(n, k): return [c for c in n if isinstance(c,list) and c and c[0]==k]
def h1(n,k):
    r=hijos(n,k); return r[0] if r else None
src, out = sys.argv[1], sys.argv[2]
pcb=parse(tok(open(src,encoding="utf8").read()))
COB="#B87333"; COBo="#8A5A2B"; SILK="#333333"; EDGE="#222222"
fig,ax=plt.subplots(figsize=(7.2,7.2))
# borde y ventanas
for r in hijos(pcb,"gr_rect"):
    capa=h1(r,"layer")[1]
    (x0,y0),(x1,y1)=[tuple(map(float,h1(r,k)[1:3])) for k in ("start","end")]
    if capa=="Edge.Cuts":
        ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fc="#F3EBDD",ec=EDGE,lw=1.4,zorder=0))
    elif capa=="Dwgs.User":   # marcas de la posición de los conectores morpho
        ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fc="none",ec=EDGE,lw=0.9,ls=(0,(4,2)),zorder=6))
# plano de masa (relleno calculado por KiCad)
for z in hijos(pcb,"zone"):
    for fpoly in hijos(z,"filled_polygon"):
        pts=[(float(p[1]),float(p[2])) for p in h1(fpoly,"pts")[1:] if p[0]=="xy"]
        ax.add_patch(Polygon(pts,closed=True,fc="#D9A877",ec="none",zorder=1))
# pistas
for s in hijos(pcb,"segment"):
    (x0,y0),(x1,y1)=[tuple(map(float,h1(s,k)[1:3])) for k in ("start","end")]
    w=float(h1(s,"width")[1])
    # ancho real en mm -> dibujar como polígono
    L=math.hypot(x1-x0,y1-y0) or 1e-9; nx,ny=-(y1-y0)/L*w/2,(x1-x0)/L*w/2
    ax.add_patch(Polygon([(x0+nx,y0+ny),(x1+nx,y1+ny),(x1-nx,y1-ny),(x0-nx,y0-ny)],fc=COB,ec="none",zorder=3))
    for (x,y) in ((x0,y0),(x1,y1)): ax.add_patch(Circle((x,y),w/2,fc=COB,ec="none",zorder=3))
# huellas
for fp in hijos(pcb,"footprint"):
    at=h1(fp,"at"); fx,fy=float(at[1]),float(at[2]); fr=float(at[3]) if len(at)>3 else 0.0
    c,s_=math.cos(math.radians(-fr)),math.sin(math.radians(-fr))
    def T(x,y): return (fx+x*c-y*s_, fy+x*s_+y*c)
    for p in hijos(fp,"pad"):
        shape=p[3]; pa=h1(p,"at"); px,py=T(float(pa[1]),float(pa[2]))
        sx,sy=map(float,h1(p,"size")[1:3]); dr=h1(p,"drill"); d=float(dr[1]) if dr and len(dr)>1 and dr[1]!="oval" else (float(dr[2]) if dr else 0)
        if shape in ("circle",): ax.add_patch(Circle((px,py),sx/2,fc=COBo,ec="none",zorder=4))
        elif shape=="rect": ax.add_patch(Rectangle((px-sx/2,py-sy/2),sx,sy,fc=COBo,ec="none",zorder=4))
        else:
            r=min(sx,sy)/2; ax.add_patch(FancyBboxPatch((px-sx/2+r,py-sy/2+r),sx-2*r,sy-2*r,boxstyle=f"round,pad={r}",fc=COBo,ec="none",zorder=4))
        if d: ax.add_patch(Circle((px,py),d/2,fc="white",ec="none",zorder=5))
    for pr in hijos(fp,"property"):
        if pr[1]!="Reference" or h1(pr,"hide"): continue
        a=h1(pr,"at"); x,y=T(float(a[1]),float(a[2]))
        ax.text(x,y,pr[2],fontsize=6.5,color=SILK,ha="center",va="center",zorder=6,fontweight="bold")
# textos de serigrafía
for t in hijos(pcb,"gr_text"):
    a=h1(t,"at"); x,y=float(a[1]),float(a[2]); ef=h1(t,"effects"); j=h1(ef,"justify") if ef else None
    ha="left" if j and "left" in j else ("right" if j and "right" in j else "center")
    big=t[1].startswith("ECG")
    ax.text(x,y,t[1],fontsize=9 if big else 5.5,color=SILK,ha=ha,va="center",zorder=6,fontweight="bold" if big else "normal")
xs=[];ys=[]
for r in hijos(pcb,"gr_rect"):
    for k in ("start","end"): xs.append(float(h1(r,k)[1])); ys.append(float(h1(r,k)[2]))
ax.set_xlim(min(xs)-2,max(xs)+2); ax.set_ylim(max(ys)+2,min(ys)-2); ax.set_aspect("equal"); ax.axis("off")
fig.savefig(out,dpi=220,bbox_inches="tight",facecolor="white",pad_inches=0.05)
