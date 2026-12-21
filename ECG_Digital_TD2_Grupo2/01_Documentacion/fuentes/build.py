"""
build.py — convierte un archivo de texto con marcas simples en un .docx con la
carátula de la plantilla de la cátedra (TD II, UTN FRBA).

Marcas (una por línea):
  # Título {#id}        título nivel 1 numerado (## nivel 2, ### nivel 3); "#*" = sin número
  - texto / 1. texto    viñeta / lista numerada ("  - " = segundo nivel)
  !fig id | ruta | pie | ancho_cm
  !figs id | ruta1 ; ruta2 | pie | ancho_cm_c/u      (dos imágenes lado a lado)
  !tab id | título | anchos relativos (opcional)    seguido de filas | a | b |
  !cod id | título      seguido de un bloque ```lenguaje ... ```
  !src id | archivo | función o L10-L40 | título
  !nota / !aviso / !ok  texto en recuadro
  !eq   fórmula centrada          !salto   salto de página
  !caratula                       !indice N
  {fig:id} {tab:id} {cod:id} {sec:id}   referencias cruzadas
  **negrita**  *cursiva*  `código`  [texto](url)
"""
import re
import sys
import os
import json
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import docx.opc.constants

AQUI = os.path.dirname(os.path.abspath(__file__))
LOGO = os.path.join(AQUI, "plantilla_x", "word", "media", "image1.jpeg")
AZUL = RGBColor(0x1F, 0x3B, 0x6E)
AZUL2 = RGBColor(0x2F, 0x54, 0x96)
GRIS_OSC = RGBColor(0x40, 0x40, 0x40)
FUENTE = "Calibri"
MONO = "Consolas"
ANCHO_UTIL_CM = 21.59 - 2 * 2.54


# ---------------------------------------------------------------- utilidades XML
def sombrear(celda, color):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def bordes_tabla(tabla, color="9A9A9A", tam=4):
    tblPr = tabla._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{lado}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(tam))
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def margenes_celda(tabla, sup=40, inf=40, izq=90, der=90):
    tblPr = tabla._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for lado, v in (("top", sup), ("bottom", inf), ("left", izq), ("right", der)):
        e = OxmlElement(f"w:{lado}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    tblPr.append(m)


def anchos(tabla, cms):
    tabla.autofit = False
    tblPr = tabla._tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblPr.append(lay)
    for fila in tabla.rows:
        for c, w in zip(fila.cells, cms):
            c.width = Cm(w)
    grid = tabla._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), cms):
        gc.set(qn("w:w"), str(int(w * 567)))


def fila_encabezado(fila):
    trPr = fila._tr.get_or_add_trPr()
    e = OxmlElement("w:tblHeader")
    e.set(qn("w:val"), "true")
    trPr.append(e)


def no_partir(fila):
    trPr = fila._tr.get_or_add_trPr()
    e = OxmlElement("w:cantSplit")
    e.set(qn("w:val"), "true")
    trPr.append(e)


def campo(parrafo, instr, texto="1"):
    r = parrafo.add_run()
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = texto
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end")
    r._r.append(f1); r._r.append(it); r._r.append(f2); r._r.append(t); r._r.append(f3)
    return r


def hipervinculo(parrafo, url, texto, tam=None):
    parte = parrafo.part
    rid = parte.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), rid)
    r = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), "1F5FBF"); rPr.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    if tam:
        s = OxmlElement("w:sz"); s.set(qn("w:val"), str(int(tam * 2))); rPr.append(s)
    r.append(rPr)
    t = OxmlElement("w:t"); t.text = texto; t.set(qn("xml:space"), "preserve"); r.append(t)
    h.append(r); parrafo._p.append(h)


def mantener_con_siguiente(p):
    p.paragraph_format.keep_with_next = True


# ---------------------------------------------------------------- documento
class Constructor:
    def __init__(self, meta, base_dir):
        self.meta, self.base = meta, base_dir
        self.d = Document()
        self.num = {"fig": 0, "tab": 0, "cod": 0}
        self.etq = {}
        self.sec = [0, 0, 0]
        self._estilos()
        s = self.d.sections[0]
        s.page_width, s.page_height = Cm(21.59), Cm(27.94)
        s.left_margin = s.right_margin = Cm(2.54)
        s.top_margin, s.bottom_margin = Cm(2.0), Cm(2.3)
        s.header_distance, s.footer_distance = Cm(1.0), Cm(1.0)

    # .......................................................... estilos
    def _estilos(self):
        st = self.d.styles
        n = st["Normal"]
        n.font.name, n.font.size = FUENTE, Pt(11)
        n.element.rPr.rFonts.set(qn("w:eastAsia"), FUENTE)
        n.paragraph_format.space_after = Pt(6)
        n.paragraph_format.line_spacing = 1.12
        for nivel, tam, antes, despues, col in ((1, 16, 18, 8, AZUL), (2, 13, 14, 6, AZUL2), (3, 11.5, 10, 4, AZUL2)):
            h = st[f"Heading {nivel}"]
            h.font.name, h.font.size, h.font.bold = FUENTE, Pt(tam), True
            h.font.color.rgb = col
            h.font.italic = False
            rpr = h.element.get_or_add_rPr()
            rf = rpr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts"); rpr.append(rf)
            for a in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
                rf.set(qn(a), FUENTE)
            for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if rf.get(qn(a)) is not None:
                    del rf.attrib[qn(a)]
            pf = h.paragraph_format
            pf.space_before, pf.space_after, pf.keep_with_next = Pt(antes), Pt(despues), True
        c = st["Caption"]
        c.font.name, c.font.size, c.font.italic, c.font.bold = FUENTE, Pt(9.5), True, False
        c.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        c.paragraph_format.space_after = Pt(10)
        for k in ("List Bullet", "List Bullet 2"):
            st[k].font.name, st[k].font.size = FUENTE, Pt(11)
            st[k].paragraph_format.space_after = Pt(3)
        for k in ("TOC 1", "TOC 2", "TOC 3"):
            try:
                st[k].font.name = FUENTE
            except KeyError:
                pass

    # .......................................................... texto con formato
    def runs(self, p, texto, tam=None, color=None):
        texto = self.refs(texto)
        patron = r"(\*\*.+?\*\*|`[^`]+`|\[[^\]]+\]\([^)]+\)|(?<![\w*])\*[^*\s][^*]*?\*(?![\w*]))"
        for parte in re.split(patron, texto):
            if not parte:
                continue
            if parte.startswith("**") and parte.endswith("**"):
                r = p.add_run(parte[2:-2]); r.bold = True
            elif parte.startswith("`") and parte.endswith("`"):
                r = p.add_run(parte[1:-1]); r.font.name = MONO
                r.font.size = Pt((tam or 11) - 1)
                r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), MONO)
            elif parte.startswith("[") and "](" in parte:
                m = re.match(r"\[([^\]]+)\]\(([^)]+)\)", parte)
                hipervinculo(p, m.group(2), m.group(1), tam)
                continue
            elif parte.startswith("*") and parte.endswith("*") and len(parte) > 2:
                r = p.add_run(parte[1:-1]); r.italic = True
            else:
                r = p.add_run(parte)
            if tam:
                r.font.size = Pt(tam)
            if color:
                r.font.color.rgb = color
        return p

    def refs(self, texto):
        def rep(m):
            k = m.group(1) + ":" + m.group(2)
            if k not in self.etq:
                print("  ! referencia desconocida:", k)
                return "??"
            return self.etq[k]
        return re.sub(r"\{(fig|tab|cod|sec):([\w\-]+)\}", rep, texto)

    # .......................................................... bloques
    def parrafo(self, texto, alin=None):
        p = self.d.add_paragraph()
        if alin == "j":
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        self.runs(p, texto)
        return p

    def titulo(self, nivel, texto, numerado, ident):
        if numerado:
            self.sec[nivel - 1] += 1
            for k in range(nivel, 3):
                self.sec[k] = 0
            n = ".".join(str(x) for x in self.sec[:nivel])
            texto = (n + ". " if nivel == 1 else n + " ") + texto
        p = self.d.add_heading(level=nivel)
        self.runs(p, texto)
        if nivel == 1 and self.meta.get("h1_nueva_pagina", True) and len(self.d.paragraphs) > 3:
            p.paragraph_format.page_break_before = True
        return p

    def viñeta(self, texto, nivel=1):
        p = self.d.add_paragraph(style="List Bullet" if nivel == 1 else "List Bullet 2")
        self.runs(p, texto)

    def numerado(self, n, texto):
        p = self.d.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent, pf.first_line_indent, pf.space_after = Cm(0.9), Cm(-0.6), Pt(3)
        pf.tab_stops.add_tab_stop(Cm(0.9))
        self.runs(p, f"{n}.\t" + texto)

    def leyenda(self, tipo, texto, arriba=False):
        nombre = {"fig": "Figura", "tab": "Tabla", "cod": "Código"}[tipo]
        p = self.d.add_paragraph(style="Caption")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if tipo == "fig" else WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(f"{nombre} {self.num[tipo]}. "); r.bold = True
        self.runs(p, texto)
        if arriba:
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.space_before = Pt(6)
            mantener_con_siguiente(p)
        return p

    def figura(self, rutas, pie, ancho):
        self.num["fig"] += 1
        p = self.d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(2)
        mantener_con_siguiente(p)
        rutas = [os.path.join(self.base, r.strip()) for r in rutas]
        anch = [ancho] * len(rutas)
        if len(rutas) > 1 and all(os.path.exists(r) for r in rutas):
            # varias imágenes: 'ancho' es el total; misma altura para todas
            from PIL import Image as _I
            ar = [(lambda im: im.width / im.height)(_I.open(r)) for r in rutas]
            h = (ancho - 0.4 * (len(rutas) - 1)) / sum(ar)
            anch = [h * a for a in ar]
        for k, ruta in enumerate(rutas):
            if not os.path.exists(ruta):
                print("  ! falta imagen:", ruta)
                p.add_run(f"[FALTA {os.path.basename(ruta)}]")
                continue
            if k:
                p.add_run("  ")
            p.add_run().add_picture(ruta, width=Cm(anch[k]))
        self.leyenda("fig", pie)

    def tabla(self, titulo, filas, rel):
        self.num["tab"] += 1
        self.leyenda("tab", titulo, arriba=True)
        nc = max(len(f) for f in filas)
        t = self.d.add_table(rows=len(filas), cols=nc)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        bordes_tabla(t); margenes_celda(t)
        if not rel:
            largos = [max(len(f[j]) if j < len(f) else 0 for f in filas) for j in range(nc)]
            rel = [min(max(l, 6), 60) for l in largos]
        tot = sum(rel)
        anchos(t, [ANCHO_UTIL_CM * r / tot for r in rel])
        for i, f in enumerate(filas):
            for j in range(nc):
                c = t.cell(i, j)
                txt = f[j] if j < len(f) else ""
                p = c.paragraphs[0]
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.0
                for k, linea in enumerate(txt.split("<br>")):
                    if k:
                        p = c.add_paragraph(); p.paragraph_format.space_after = Pt(0)
                    self.runs(p, linea.strip(), tam=9.5)
                if i == 0:
                    sombrear(c, "E8E8E8")
                    for r in p.runs:
                        r.bold = True
            if i == 0:
                fila_encabezado(t.rows[0])
            no_partir(t.rows[i])
            # tablas cortas: mantener todas las filas en la misma página
            if (len(filas) <= 14 and i < len(filas) - 1) or i == 0:
                for c in t.rows[i].cells:
                    for pp in c.paragraphs:
                        pp.paragraph_format.keep_with_next = True
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def codigo(self, lineas, titulo=None):
        if self.d.paragraphs and 0 < len(self.d.paragraphs[-1].text) < 160:
            mantener_con_siguiente(self.d.paragraphs[-1])   # rótulo corto: no dejarlo huérfano
        if titulo is not None:
            self.num["cod"] += 1
            self.leyenda("cod", titulo, arriba=True)
        t = self.d.add_table(rows=1, cols=1)
        bordes_tabla(t, "C8CED8", 4); margenes_celda(t, 60, 60, 120, 120)
        anchos(t, [ANCHO_UTIL_CM])
        c = t.cell(0, 0); sombrear(c, "F5F5F5")
        if len(lineas) <= 60:   # que el bloque no se corte entre páginas
            trPr = t.rows[0]._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        p = c.paragraphs[0]
        for k, ln in enumerate(lineas):
            if k:
                p = c.add_paragraph()
            pf = p.paragraph_format
            pf.space_after = Pt(0); pf.space_before = Pt(0); pf.line_spacing = 1.0
            r = p.add_run(ln.replace("\t", "    ") or " ")
            r.font.name = MONO; r.font.size = Pt(8)
            r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), MONO)
            if ln.lstrip().startswith(("/*", "*", "//", "#")) and not ln.lstrip().startswith(("#include", "#define", "#if", "#else", "#endif")):
                r.font.color.rgb = RGBColor(0x60, 0x60, 0x60)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)

    def recuadro(self, tipo, texto):
        """Nota o advertencia: frase en gris oscuro, sin recuadro ni color de fondo."""
        p = self.d.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        pref = {"nota": "Nota: ", "aviso": "Advertencia: ", "ok": ""}[tipo]
        if pref:
            r = p.add_run(pref); r.bold = True; r.font.color.rgb = GRIS_OSC
        self.runs(p, texto, color=GRIS_OSC)
        return p

    def ecuacion(self, texto):
        p = self.d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(self.refs(texto)); r.italic = True; r.font.name = "Cambria Math"
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), "Cambria Math")

    def salto(self):
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # .......................................................... carátula e índice
    def caratula(self):
        m = self.meta
        t = self.d.add_table(rows=12, cols=2)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        bordes_tabla(t, "000000", 6); margenes_celda(t, 30, 30, 80, 80)
        anchos(t, [6.24, 10.25])
        for i in (0, 1, 2):
            t.cell(i, 0).merge(t.cell(i, 1))
        p = t.cell(0, 0).paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(14); p.paragraph_format.space_after = Pt(14)
        p.add_run().add_picture(LOGO, width=Cm(13.5))
        for i, (txt, tam) in ((1, (m["doc_titulo"], 18)), (2, ("Universidad Tecnológica Nacional – Facultad Regional Buenos Aires", 13))):
            c = t.cell(i, 0); p = c.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(10 if i == 1 else 4)
            p.paragraph_format.space_after = Pt(10 if i == 1 else 4)
            r = p.add_run(txt); r.bold = True; r.font.size = Pt(tam)
            if i == 1 and m.get("doc_subtitulo"):
                p2 = c.add_paragraph(); p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p2.paragraph_format.space_after = Pt(8)
                r = p2.add_run(m["doc_subtitulo"]); r.bold = True; r.font.size = Pt(13)
        filas = [("Materia:", ["Técnicas Digitales II"]), ("Curso:", ["R4001"]),
                 ("Cuerpo docente:", ["Ing. Juan Manuel Cruz", "Ing. Juan Carlos Paradiso", "Ing. Juan Ignacio Bacigalupo"]),
                 ("Título del Proyecto:", [m["proyecto"]]), ("Número de grupo:", ["2"]),
                 ("Integrantes del grupo:", [m["integrantes"][0]]), ("Integrantes del grupo:", [m["integrantes"][1]]),
                 ("Integrantes del grupo:", [m["integrantes"][2]]), ("Año de cursada:", ["2026"])]
        for k, (lab, vals) in enumerate(filas):
            i = k + 3
            for j, txts in ((0, [lab]), (1, vals)):
                c = t.cell(i, j)
                for n, tx in enumerate(txts):
                    p = c.paragraphs[0] if n == 0 else c.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_after = Pt(0)
                    r = p.add_run(tx); r.font.size = Pt(11)
                    if i == 6 and j == 1:
                        r.bold = True
        # Fusiona visualmente las tres filas de integrantes en la columna de rótulo
        t.cell(8, 0).merge(t.cell(10, 0))
        c = t.cell(8, 0)
        for p in c.paragraphs[1:]:
            p._p.getparent().remove(p._p)
        p = self.d.add_paragraph(); p.paragraph_format.space_before = Pt(18)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if m.get("portada_img"):
            p.add_run().add_picture(os.path.join(self.base, m["portada_img"]), width=Cm(m.get("portada_cm", 9)))
        p = self.d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(m.get("fecha", "Diciembre de 2026")); r.font.size = Pt(11); r.font.color.rgb = AZUL2
        self._salto_pend = True

    def indice(self, niveles):
        p = self.d.add_paragraph()
        p.paragraph_format.page_break_before = True
        r = p.add_run("Índice"); r.bold = True; r.font.size = Pt(16); r.font.color.rgb = AZUL
        p = self.d.add_paragraph()
        campo(p, f'TOC \\o "1-{niveles}" \\h \\z \\u', "Hacer clic derecho > Actualizar campo para ver el índice.")
        self.salto()

    def encabezado_pie(self):
        s = self.d.sections[0]
        s.different_first_page_header_footer = True
        hp = s.header.paragraphs[0]
        hp.text = ""
        r = hp.add_run(self.meta["encabezado"]); r.font.size = Pt(8.5); r.font.color.rgb = RGBColor(0x55, 0x60, 0x70)
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pPr = hp._p.get_or_add_pPr(); bdr = OxmlElement("w:pBdr"); b = OxmlElement("w:bottom")
        b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "4"); b.set(qn("w:space"), "1"); b.set(qn("w:color"), "A0A0A0")
        bdr.append(b); pPr.append(bdr)
        fp = s.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for txt, instr in (("Página ", None), (None, "PAGE"), (" de ", None), (None, "NUMPAGES")):
            if instr:
                r = campo(fp, instr, "1")
            else:
                r = fp.add_run(txt)
            r.font.size = Pt(9); r.font.color.rgb = RGBColor(0x55, 0x60, 0x70)


# ---------------------------------------------------------------- extracción de código C
def extraer(archivo, sel):
    lineas = open(archivo, encoding="utf-8", errors="replace").read().splitlines()
    m = re.match(r"L(\d+)-L(\d+)$", sel)
    if m:
        import textwrap
        return textwrap.dedent("\n".join(lineas[int(m.group(1)) - 1:int(m.group(2))])).splitlines()
    pat = re.compile(r"^[A-Za-z_][\w \*]*\b" + re.escape(sel) + r"\s*\(")
    for i, ln in enumerate(lineas):
        if pat.match(ln) and not ln.rstrip().endswith(";"):
            j = i
            while j < len(lineas) and lineas[j].rstrip() != "}":
                j += 1
            return lineas[i:j + 1]
    raise ValueError(f"no encontré {sel} en {archivo}")


# ---------------------------------------------------------------- lector de marcas
def leer(ruta):
    bloques, buf = [], []
    lineas = open(ruta, encoding="utf-8").read().splitlines()
    i = 0

    def cerrar():
        if buf:
            bloques.append(("par", " ".join(x.strip() for x in buf)))
            buf.clear()
    pend_cod = None
    while i < len(lineas):
        ln = lineas[i]
        s = ln.strip()
        if s.startswith("%%"):
            i += 1; continue
        if s.startswith("```"):
            cerrar()
            j = i + 1; cod = []
            while j < len(lineas) and not lineas[j].strip().startswith("```"):
                cod.append(lineas[j]); j += 1
            bloques.append(("code", cod, pend_cod)); pend_cod = None
            i = j + 1; continue
        if not s:
            cerrar(); i += 1; continue
        m = re.match(r"^(#{1,3})(\*?)\s+(.*?)\s*(\{#([\w\-]+)\})?$", s)
        if m:
            cerrar(); bloques.append(("h", len(m.group(1)), m.group(3), m.group(2) != "*", m.group(5))); i += 1; continue
        if s.startswith("!"):
            cerrar()
            cmd, _, resto = s[1:].partition(" ")
            partes = [x.strip() for x in resto.split("|")] if resto else []
            if cmd == "tab":
                filas = []
                j = i + 1
                while j < len(lineas) and lineas[j].strip().startswith("|"):
                    celdas = [c.strip() for c in lineas[j].strip().strip("|").split("|")]
                    filas.append(celdas); j += 1
                bloques.append(("tab", partes, filas)); i = j; continue
            if cmd == "cod":
                pend_cod = partes; i += 1; continue
            bloques.append((cmd, partes, resto)); i += 1; continue
        if re.match(r"^\s{2,}- ", ln):
            cerrar(); bloques.append(("li2", s[2:])); i += 1; continue
        if s.startswith("- "):
            cerrar(); bloques.append(("li", s[2:])); i += 1; continue
        m = re.match(r"^(\d+)\.\s+(.*)", s)
        if m and not buf:
            bloques.append(("num", m.group(1), m.group(2))); i += 1; continue
        buf.append(ln); i += 1
    cerrar()
    return bloques


def construir(fuente, salida, meta, base):
    bl = leer(fuente)
    c = Constructor(meta, base)
    # 1) numeración para referencias
    sec = [0, 0, 0]; n = {"fig": 0, "tab": 0, "cod": 0}
    for b in bl:
        if b[0] == "h" and b[3]:
            nivel = b[1]; sec[nivel - 1] += 1
            for k in range(nivel, 3):
                sec[k] = 0
            if b[4]:
                c.etq["sec:" + b[4]] = ".".join(str(x) for x in sec[:nivel])
        elif b[0] in ("fig", "figs", "tab"):
            k = "fig" if b[0] in ("fig", "figs") else "tab"
            n[k] += 1
            if b[1] and b[1][0]:
                c.etq[f"{k}:{b[1][0]}"] = ("Figura " if k == "fig" else "Tabla ") + str(n[k])
        elif b[0] in ("code", "src") and (b[2] if b[0] == "code" else True):
            n["cod"] += 1
            ident = (b[2][0] if b[0] == "code" else b[1][0])
            if ident:
                c.etq["cod:" + ident] = "Código " + str(n["cod"])
    # 2) documento
    c.encabezado_pie()
    for b in bl:
        t = b[0]
        if t == "par":
            c.parrafo(b[1])
        elif t == "h":
            c.titulo(b[1], b[2], b[3], b[4])
        elif t == "li":
            c.viñeta(b[1])
        elif t == "li2":
            c.viñeta(b[1], 2)
        elif t == "num":
            c.numerado(b[1], b[2])
        elif t == "fig":
            _, ruta, pie, *w = b[1]
            c.figura([ruta], pie, float(w[0]) if w else 15.0)
        elif t == "figs":
            _, rutas, pie, *w = b[1]
            c.figura(rutas.split(";"), pie, float(w[0]) if w else 7.5)
        elif t == "tab":
            partes, filas = b[1], b[2]
            rel = [float(x) for x in partes[2].split(",")] if len(partes) > 2 and partes[2] else None
            c.tabla(partes[1], filas, rel)
        elif t == "code":
            c.codigo(b[1], b[2][1] if b[2] else None)
        elif t == "src":
            ident, archivo, sel, titulo = b[1]
            c.codigo(extraer(os.path.join(meta["proyecto_dir"], archivo), sel), titulo)
        elif t in ("nota", "aviso", "ok"):
            c.recuadro(t, b[2])
        elif t == "eq":
            c.ecuacion(b[2])
        elif t == "salto":
            c.salto()
        elif t == "caratula":
            c.caratula()
        elif t == "indice":
            c.indice(int(b[2] or 2))
        else:
            print("  ! marca desconocida:", t)
    c.d.save(salida)
    print("generado:", salida, "| figuras", c.num["fig"], "tablas", c.num["tab"], "códigos", c.num["cod"])


if __name__ == "__main__":
    fuente, salida, metaf = sys.argv[1], sys.argv[2], sys.argv[3]
    meta = json.load(open(metaf, encoding="utf-8"))
    construir(fuente, salida, meta, AQUI)
