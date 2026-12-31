"""
ecg_monitor_usb.py — Interfaz gráfica del Monitor de ECG (TD II, UTN FRBA)
==========================================================================

Dos usos en la misma ventana:

EN VIVO   Recibe por USB (dispositivo HID, sin puerto COM) el ECG y los parámetros que el
          equipo muestra en su pantalla:
            * Trazo de ECG en movimiento (últimos 5 s) sobre papel de ECG.
            * Panel con FC, R-R, QRS, onda R y variabilidad, con su rango
              normal y el estado NORMAL / ALTO / BAJO, igual que el equipo.
            * Estado de la señal (OK / RUIDO / LEAD OFF / APAGADO / alarma).
            * Opción de grabar lo recibido en un CSV de la PC.

ARCHIVO   Abre un registro guardado en la microSD del equipo (ECG_nnnn.CSV) o
          grabado por esta interfaz (ECG_PC_*.csv) para revisarlo:
            * Reproducir / pausar, velocidad x1 a x10, barra de desplazamiento.
            * Saltar al evento anterior / siguiente (marcados desde el menú).
            * Tendencia de FC de todo el registro (clic para ir a ese momento).
            * Resumen: duración, FC media / mín / máx, % de señal confiable,
              latidos, eventos e índice de ruido.

Herramientas: Tkinter (ventanas, viene con Python), matplotlib (gráfico)
y hidapi (USB HID). Instalación:  pip install -r requirements.txt

Uso:
    python ecg_monitor_usb.py                       abre la ventana; tocar "Conectar"
    python ecg_monitor_usb.py --conectar            conecta directo al equipo
    python ecg_monitor_usb.py --archivo F:\\ECG_0005.CSV   abre un registro de la SD
    python ecg_monitor_usb.py --archivo F:\\ECG_0005.CSV --desde 120   (desde el segundo 120)
    python ecg_monitor_usb.py --demo                sin placa: simula el envío USB con un registro

Reporte HID de 64 bytes (ver Core/Inc/ecg_usb.h): cantidad de bytes de texto,
número de reporte (0 a 255) y hasta 62 bytes de texto. Al unirlos se obtiene el
protocolo, con una línea por mensaje:
    E,<base>,<v0>,...,<v24>     25 muestras (counts, 250 Hz), cada 100 ms
    P,<fc>,<rr>,<qrs>,<r>,<var>,<reg>,<sqi>,<cc>,<lead>,<med>,<pausa>,<rec>,<alarma>,<filtro>
    B,<r>                        latido válido (índice de la onda R)
    I,ECG_TD2,<ver>,<fs>,<counts_por_mV>
"""
import argparse
import csv
import datetime
import glob
import os
import queue
import sys
import threading
import time
import warnings
from collections import deque

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import MultipleLocator, FuncFormatter
from matplotlib.collections import LineCollection

try:
    import hid
    if not hasattr(hid, "device"):       # es el paquete "hid", no "hidapi"
        hid = None
except ImportError:                      # se avisa al intentar conectar
    hid = None

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS_DIR = os.path.normpath(os.path.join(AQUI, "..", "analisis_python", "datos"))
DEMO_CSV = os.path.join(DATOS_DIR, "ECG_0003.CSV")

# Identificación USB del equipo (Custom HID de ST, generado por CubeMX)
USB_VID, USB_PID = 0x0483, 0x5750
USB_PRODUCTO = "ECG TD2"
REPORTE = 64                 # bytes de cada reporte HID

FS_DEF = 250                 # muestras por segundo (lo confirma la línea I)
CPM_DEF = 1365.0             # counts del ADC por mV (lo confirma la línea I)
BLOQUE = 25                  # muestras por línea E
VENTANA_S = 5.0              # segundos visibles en el gráfico
HISTORIA_S = 10.0            # segundos guardados en memoria
REFRESCO_MS = 60             # período de actualización de la ventana

# Ubicación de los ejes en la figura [izq, abajo, ancho, alto]
POS_VIVO = [0.07, 0.11, 0.91, 0.84]      # solo el ECG
POS_ARCH = [0.07, 0.39, 0.91, 0.57]      # ECG arriba ...
POS_TEND = [0.07, 0.09, 0.91, 0.18]      # ... y tendencia de FC abajo
XLABEL_VIVO = "tiempo [s]  (papel de ECG: cuadro grande 0,2 s × 0,5 mV)"
XLABEL_ARCH = "tiempo [s] antes del cursor  (papel de ECG: cuadro grande 0,2 s × 0,5 mV)"

# Colores (estilo monitor: fondo oscuro, trazo verde, papel rojo)
C_FONDO = "#0b1220"
C_PANEL = "#13203a"
C_TEXTO = "#e5e7eb"
C_SUAVE = "#94a3b8"
C_VERDE = "#22c55e"
C_AMAR = "#facc15"
C_ROJO = "#ef4444"
C_GRIS = "#64748b"
C_CIAN = "#38bdf8"

# Parámetros del panel: (clave, nombre, unidad, mín normal, máx normal, texto de referencia)
PARAMS = [("fc", "FC", "lpm", 60, 100, "60 – 100 lpm"),
          ("rr", "R-R", "ms", 600, 1000, "600 – 1000 ms"),
          ("qrs", "QRS", "ms", 0, 119, "< 120 ms"),
          ("r", "Onda R", "mV", 0.5, 2.0, "0,5 – 2,0 mV"),
          ("var", "VAR R-R", "%", 0, 19, "< 20 %")]
CAMPOS_P = ["fc", "rr", "qrs", "r", "var", "reg", "sqi", "cc", "lead", "med", "pausa", "rec", "alarma", "filtro"]


def mmss(s, decimas=False):
    """Segundos -> 'mm:ss' (o 'mm:ss.d')."""
    m, r = divmod(max(0.0, s), 60)
    return f"{int(m):02d}:{r:04.1f}" if decimas else f"{int(m):02d}:{int(r):02d}"


# ===========================================================================
# Protocolo: interpreta las líneas que manda el equipo
# ===========================================================================
class Protocolo:
    """Estado de lo recibido. Una línea mal formada se descarta y se cuenta."""

    def __init__(self):
        self.fs = FS_DEF
        self.cpm = CPM_DEF
        self.n = int(HISTORIA_S * FS_DEF)
        self.buf = np.full(self.n, np.nan)        # counts; NaN = sin dato
        self.siguiente = None                     # índice absoluto esperado
        self.latidos = deque(maxlen=200)          # índices absolutos de las R
        self.p = None                             # último dict de parámetros
        self.id = None
        self.lineas_ok = 0
        self.lineas_mal = 0
        self.bloques_perdidos = 0
        self.ultimo_dato = 0.0

    def linea(self, txt):
        """Procesa una línea. Devuelve (base, muestras) si era una línea E."""
        campos = txt.strip().split(",")
        try:
            tipo = campos[0]
            if tipo == "E" and len(campos) == 2 + BLOQUE:
                base = int(campos[1])
                vals = np.array([int(x) for x in campos[2:]], dtype=float)
                self._agregar(base, vals)
                self.lineas_ok += 1
                self.ultimo_dato = time.time()
                return base, vals
            if tipo == "P" and len(campos) == 1 + len(CAMPOS_P):
                v = [int(x) for x in campos[1:]]
                self.p = dict(zip(CAMPOS_P, v))
                self.p["r"] = self.p["r"] / 100.0    # centésimas de mV -> mV
            elif tipo == "B" and len(campos) == 2:
                self.latidos.append(int(campos[1]))
            elif tipo == "I" and len(campos) == 5 and campos[1] == "ECG_TD2":
                self.id = campos[1] + " v" + campos[2]
                fs, cpm = int(campos[3]), float(campos[4])
                if fs != self.fs:
                    self.fs, self.n = fs, int(HISTORIA_S * fs)
                    self.reiniciar()
                self.cpm = cpm
            else:
                raise ValueError(txt)
            self.lineas_ok += 1
        except (ValueError, IndexError):
            self.lineas_mal += 1            # p. ej. la primera línea, cortada
        return None

    def _agregar(self, base, vals):
        k = len(vals)
        if self.siguiente is not None and base != self.siguiente:
            salto = base - self.siguiente
            if 0 < salto <= 10 * self.n:          # bloques perdidos: hueco con NaN
                self.bloques_perdidos += salto // BLOQUE
                hueco = min(salto, self.n)
                self.buf = np.roll(self.buf, -hueco)
                self.buf[-hueco:] = np.nan
            else:                                  # el equipo se reinició
                self.reiniciar()
        self.buf = np.roll(self.buf, -k)
        self.buf[-k:] = vals
        self.siguiente = base + k

    def reiniciar(self):
        self.buf = np.full(self.n, np.nan)
        self.siguiente = None
        self.latidos.clear()


# ===========================================================================
# Registro: un archivo CSV completo (de la microSD del equipo o de la PC)
# ===========================================================================
class Registro:
    """Carga un registro entero en arreglos de numpy (counts del ADC, 250 Hz).

    Formatos aceptados (se reconocen por el encabezado):
      microSD  muestra,ecg,bpm,rr_ms,qrs_ms,r_mv,sqi,evento     (firmware actual)
      microSD  muestra,ecg|adc,bpm,rr_ms,qrs_ms,r_mv[,sqi]       (versiones anteriores)
      PC       muestra,tiempo_s,ecg_mV,fc,rr_ms,qrs_ms,r_mV,sqi,lead_off
    """

    def __init__(self, ruta):
        self.ruta = ruta
        self.nombre = os.path.basename(ruta)
        self.fs, self.cpm = FS_DEF, CPM_DEF
        with open(ruta, encoding="ascii", errors="replace") as f:
            lineas = f.read().splitlines()
        enc = [h.strip() for h in lineas[0].split(",")] if lineas else []
        if not ({"ecg", "adc", "ecg_mV"} & set(enc)):
            raise ValueError("no tiene el encabezado de un registro del monitor de ECG")
        # Una fila cortada (corte de alimentación mientras grababa) se descarta.
        comas = len(enc) - 1
        filas = [ln for ln in lineas[1:] if ln.count(",") == comas]
        del lineas
        if not filas:
            raise ValueError("el archivo no tiene muestras")
        datos = np.loadtxt(filas, delimiter=",", ndmin=2)     # lector en C: rápido
        del filas
        col = {k: datos[:, j] for j, k in enumerate(enc)}
        n = len(datos)

        def num(*claves):
            for k in claves:
                if k in col:
                    return col[k].astype(float)
            return np.zeros(n)

        if "ecg_mV" in col:
            self.origen = "PC (grabado con esta interfaz)"
            ecg = num("ecg_mV") * self.cpm
        else:
            self.origen = "microSD del equipo"
            ecg = num("ecg", "adc")
        bpm, rr, qrs, r = num("bpm", "fc"), num("rr_ms"), num("qrs_ms"), num("r_mv", "r_mV")
        sqi = (num("sqi") > 0) if "sqi" in col else (bpm > 0)
        ev = num("evento") > 0
        lead = (num("lead_off") > 0) if "lead_off" in col else None

        # Huecos (bloques USB perdidos al grabar en la PC): se rellenan con NaN
        # para que los tiempos del registro sigan siendo exactos.
        if "muestra" in col and n > 1:
            m = col["muestra"].astype(np.int64)
            dm = np.diff(m)
            if (dm >= 1).all() and (dm > 1).any() and m[-1] - m[0] < 4 * n:
                idx = m - m[0]

                def expandir(a, relleno):
                    b = np.full(int(idx[-1]) + 1, relleno, dtype=a.dtype)
                    b[idx] = a
                    return b
                ecg = expandir(ecg, np.nan)
                bpm, rr, qrs, r = (expandir(a, 0.0) for a in (bpm, rr, qrs, r))
                sqi, ev = expandir(sqi, False), expandir(ev, False)
                if lead is not None:
                    lead = expandir(lead, False)
                n = len(ecg)

        if lead is None:
            # Electrodo suelto: el equipo graba bloques de 25 ceros exactos.
            nb = n // BLOQUE
            lead = np.zeros(n, dtype=bool)
            lead[:nb * BLOQUE] = np.repeat((ecg[:nb * BLOQUE].reshape(nb, BLOQUE) == 0).all(axis=1), BLOQUE)

        self.n = n
        self.ecg, self.bpm, self.rr, self.qrs, self.r = ecg, bpm, rr, qrs, r
        self.lead = lead
        self.sqi = sqi & ~lead & np.isfinite(ecg)
        self.eventos = np.flatnonzero(ev)
        self._tend = None
        self.picos = self._ondas_r()
        self.resumen = self._resumen()

    def _ondas_r(self):
        """Ondas R (para marcarlas y calcular la variabilidad): máximos locales
        en ±100 ms, mayores al 60 % de la amplitud típica de sus 10 s, con
        señal confiable y separados al menos 200 ms."""
        x = np.where(self.sqi, self.ecg, np.nan)
        fin = np.isfinite(x)
        w = 25
        if fin.sum() < self.fs or self.n <= 2 * w:
            return np.array([], dtype=int)
        if np.percentile(x[fin], 0.5) < -np.percentile(x[fin], 99.5):
            x = -x                                    # R negativas (electrodos invertidos)
        x = np.where(fin, x, -np.inf)
        umbral = np.full(self.n, np.inf)
        paso = 10 * self.fs
        for b in range(0, self.n, paso):
            seg = x[b:b + paso]
            seg = seg[np.isfinite(seg)]
            if len(seg) > self.fs:
                umbral[b:b + paso] = 0.6 * np.percentile(seg, 99.5)
        maxloc = np.full(self.n, np.inf)
        maxloc[w:-w] = sliding_window_view(x, 2 * w + 1).max(axis=1)
        picos = []
        for i in np.flatnonzero((x == maxloc) & (x > umbral)):
            if not picos or i - picos[-1] > 50:      # un pico por latido
                picos.append(int(i))
        return np.array(picos, dtype=int)

    def variabilidad(self, i):
        """VAR R-R [%] = (máx - mín) / media de los R-R de las últimas 6 ondas R
        antes de la muestra i (None si no hay latidos recientes)."""
        k = int(np.searchsorted(self.picos, i, side="right"))
        rs = self.picos[max(0, k - 6):k]
        d = np.diff(rs)
        if len(d) < 3 or i - rs[-1] > 3 * self.fs or d.max() > 2 * self.fs:
            return None
        return int(100 * (d.max() - d.min()) / d.mean())

    def parametros(self, i):
        """Lo que mostraba el equipo en la muestra i, con las claves de la línea P."""
        i = int(np.clip(i, 0, self.n - 1))
        if not np.isfinite(self.ecg[i]):
            return None                               # hueco del registro
        var = self.variabilidad(i)
        return {"fc": int(self.bpm[i]), "rr": int(self.rr[i]), "qrs": int(self.qrs[i]),
                "r": float(self.r[i]), "var": var, "reg": int(var is not None and var < 20),
                "sqi": int(self.sqi[i]), "cc": 0, "lead": int(self.lead[i]), "med": 1,
                "pausa": 0, "rec": 0, "alarma": 0, "filtro": 0}

    def tendencia(self):
        """FC de todo el registro, un valor por segundo (NaN sin señal confiable)."""
        if self._tend is None:
            s = self.n // self.fs
            fc = np.where(self.sqi & (self.bpm > 0), self.bpm, np.nan)[:s * self.fs].reshape(s, self.fs)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)       # segundos sin datos
                med = np.nanmedian(fc, axis=1) if s else np.array([])
            self._tend = (np.arange(s) + 0.5, med)
        return self._tend

    def _resumen(self):
        fc = self.tendencia()[1]
        fc = fc[np.isfinite(fc)]
        ok = self.sqi & (self.bpm > 0)
        # Índice de ruido: variación de la señal entre muestras consecutivas
        # (mediana de los desvíos absolutos, en µV), solo con señal confiable.
        # La mediana ignora los QRS; sirve para comparar registros entre sí.
        m = self.sqi[1:] & self.sqi[:-1]
        d = np.diff(self.ecg)[m] / self.cpm * 1000.0
        ruido = (1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2)) if len(d) > 2 * self.fs else None
        return {"dur": self.n / self.fs,
                "fc_med": float(self.bpm[ok].mean()) if ok.any() else None,
                "fc_min": float(fc.min()) if len(fc) else None,
                "fc_max": float(fc.max()) if len(fc) else None,
                "latidos": len(self.picos),
                "confiable": 100.0 * self.sqi.mean(),
                "eventos": len(self.eventos),
                "ruido": ruido}


# ===========================================================================
# Fuentes de datos en vivo (cada una corre en su propio hilo y entrega líneas)
# ===========================================================================
class Reportes:
    """Une los reportes HID y entrega las líneas de texto completas."""

    def __init__(self):
        self.resto = b""                  # línea que sigue en el próximo reporte
        self.siguiente = None             # número de reporte esperado
        self.perdidos = 0

    def agregar(self, r):
        r = bytes(r)
        if len(r) < 3 or not 1 <= r[0] <= len(r) - 2:
            return []
        if self.siguiente is not None and r[1] != self.siguiente:
            self.perdidos += (r[1] - self.siguiente) & 0xFF
            self.resto = b""              # falta un pedazo: no mezclar dos líneas
        self.siguiente = (r[1] + 1) & 0xFF
        *lineas, self.resto = (self.resto + r[2:2 + r[0]]).split(b"\r\n")
        return [ln.decode("ascii", errors="ignore") for ln in lineas]


class FuenteHID(threading.Thread):
    """Lee los reportes USB HID del equipo."""

    def __init__(self, ruta, cola):
        super().__init__(daemon=True)
        self.ruta, self.cola = ruta, cola
        self.activo = True

    def run(self):
        dev = hid.device()
        try:
            dev.open_path(self.ruta)
        except Exception:
            self.cola.put(("error", "No se pudo abrir el equipo: tocar ↻ y volver a conectar"))
            return
        try:
            self.cola.put(("estado", "Conectado por USB HID"))
            reportes = Reportes()
            while self.activo:
                r = dev.read(REPORTE, 200)          # espera hasta 200 ms
                if r:
                    for ln in reportes.agregar(r):
                        self.cola.put(("linea", ln))
        except Exception:                           # desenchufado
            self.cola.put(("error", "Se perdió la conexión USB con el equipo"))
        finally:
            dev.close()

    def detener(self):
        self.activo = False


class FuenteDemo(threading.Thread):
    """Reproduce un registro en tiempo real generando exactamente las mismas
    líneas que manda el firmware (para probar la interfaz sin la placa)."""

    def __init__(self, ruta, cola, desde_s=0.0):
        super().__init__(daemon=True)
        self.ruta, self.cola = ruta, cola
        self.desde = int(desde_s * FS_DEF) // BLOQUE * BLOQUE
        self.activo = True

    def run(self):
        try:
            reg = Registro(self.ruta)
        except (OSError, ValueError) as e:
            self.cola.put(("error", f"No se pudo abrir {os.path.basename(self.ruta)}: {e}"))
            return
        self.cola.put(("estado", f"DEMO: {reg.nombre} ({reg.n / FS_DEF:.0f} s)"))
        k = self.desde if self.desde + BLOQUE <= reg.n else 0
        ip = int(np.searchsorted(reg.picos, k))
        t0 = time.time() - k / FS_DEF
        while self.activo:
            if k + BLOQUE > reg.n:                    # vuelve a empezar (la PC lo ve
                k, ip = 0, 0                          # como un reinicio del equipo)
                t0 = time.time()
            blq = reg.ecg[k:k + BLOQUE]
            lineas = []
            if np.isfinite(blq).all():                # un hueco del archivo = bloque perdido
                if (k // BLOQUE) % 20 == 0:
                    lineas.append(f"I,ECG_TD2,1,{FS_DEF},{int(CPM_DEF)}")
                lineas.append("E," + str(k) + "," + ",".join(str(int(v)) for v in blq))
            while ip < len(reg.picos) and reg.picos[ip] < k + BLOQUE:
                if lineas:
                    lineas.append(f"B,{reg.picos[ip]}")
                ip += 1
            p = reg.parametros(k + BLOQUE - 1)
            if lineas and p is not None:
                lineas.append("P," + ",".join(str(x) for x in (
                    p["fc"], p["rr"], p["qrs"], int(round(p["r"] * 100)), p["var"] or 0, p["reg"],
                    p["sqi"], 0, p["lead"], 1, 0, 1, 0, 0)))
            for ln in lineas:
                self.cola.put(("linea", ln))
            k += BLOQUE
            espera = t0 + k / FS_DEF - time.time()    # ritmo real: 10 bloques por segundo
            if espera > 0:
                time.sleep(espera)

    def detener(self):
        self.activo = False


def equipos_disponibles():
    """Lista (ruta, nombre) de los equipos HID conectados; el ECG va primero.

    El VID/PID es el genérico de ST para Custom HID: otra placa podría usar el
    mismo, por eso también se mira el nombre del producto."""
    if hid is None:
        return []
    lst = []
    for d in hid.enumerate(USB_VID, USB_PID):
        nombre = d.get("product_string") or "Dispositivo HID"
        lst.append((0 if USB_PRODUCTO in nombre else 1, d["path"],
                    f"{nombre}  (HID {USB_VID:04X}:{USB_PID:04X})"))
    return [(r, n) for _, r, n in sorted(lst)]


def carpeta_sd():
    """Primera unidad extraíble (lector de tarjetas) con archivos ECG_*.CSV."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        previo = k32.SetErrorMode(1)          # sin el aviso "no hay disco en la unidad"
        try:
            mascara = k32.GetLogicalDrives()
            for i in range(26):
                raiz = chr(65 + i) + ":\\"
                if (mascara >> i) & 1 and k32.GetDriveTypeW(raiz) == 2 and glob.glob(raiz + "ECG_*.CSV"):
                    return raiz
        finally:
            k32.SetErrorMode(previo)
    except Exception:
        pass
    return None


def paso_marcas(dur):
    """Separación de las marcas del eje de tiempo de la tendencia [s]."""
    for limite, paso in ((60, 10), (180, 30), (600, 60), (1800, 300), (3600, 600)):
        if dur <= limite:
            return paso
    return 1200


# ===========================================================================
# Ventana principal
# ===========================================================================
class Monitor:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.proto = Protocolo()
        self.cola = queue.Queue()
        self.fuente = None
        self.archivo = None                 # CSV de la PC mientras se graba
        self.escritor = None
        self.ylim = (-1.0, 1.5)
        # Modo archivo
        self.modo = "vivo"                  # "vivo" (USB o demo) o "archivo"
        self.reg = None                     # registro abierto
        self.pos = 0.0                      # muestra donde termina la ventana visible
        self.reproduciendo = False
        self.vel = 1.0
        self.t_prev = time.time()
        self.arrastrando = False            # el usuario mueve la barra
        self.sucio = True                   # hay que redibujar el registro
        self.carpeta = DATOS_DIR            # última carpeta usada

        root.title("Monitor de ECG — TD II UTN FRBA")
        root.configure(bg=C_FONDO)
        root.geometry("1220x720")
        root.minsize(1060, 640)
        self._estilos()
        self._barra()
        self._barra_archivo()
        self._cuerpo()
        self.actualizar_equipos()
        root.protocol("WM_DELETE_WINDOW", self.salir)
        root.after(REFRESCO_MS, self.tick)

        if args.archivo:
            self.abrir_archivo(args.archivo, args.desde)
        elif args.demo is not None:
            self.iniciar_demo(args.demo or DEMO_CSV)
        elif args.conectar:
            self.alternar_conexion()

    # ---------------------------------------------------------------- interfaz
    def _estilos(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure("TFrame", background=C_FONDO)
        st.configure("Barra.TFrame", background=C_PANEL)
        st.configure("TLabel", background=C_PANEL, foreground=C_TEXTO, font=("Segoe UI", 10))
        st.configure("TButton", font=("Segoe UI", 10), padding=(10, 4))
        st.configure("TCheckbutton", background=C_PANEL, foreground=C_TEXTO, font=("Segoe UI", 10))

    def _barra(self):
        b = self.barra = ttk.Frame(self.root, style="Barra.TFrame", padding=(10, 8))
        b.pack(side="top", fill="x")
        ttk.Label(b, text="Equipo:").pack(side="left")
        self.cb_equipo = ttk.Combobox(b, width=38, state="readonly")
        self.cb_equipo.pack(side="left", padx=(6, 6))
        ttk.Button(b, text="↻", width=3, command=self.actualizar_equipos).pack(side="left")
        self.bt_con = ttk.Button(b, text="Conectar", command=self.alternar_conexion)
        self.bt_con.pack(side="left", padx=(8, 0))
        ttk.Button(b, text="Abrir archivo SD…", command=self.abrir_archivo).pack(side="left", padx=(8, 0))
        ttk.Button(b, text="Demo", command=lambda: self.iniciar_demo(None)).pack(side="left", padx=(8, 0))
        self.bt_rec = ttk.Button(b, text="● Grabar CSV", command=self.alternar_grabacion)
        self.bt_rec.pack(side="left", padx=(8, 0))
        self.var_inv = tk.BooleanVar(value=False)
        self.var_inv.trace_add("write", lambda *_: setattr(self, "sucio", True))
        ttk.Checkbutton(b, text="Invertir", variable=self.var_inv).pack(side="left", padx=(12, 0))
        self.lb_con = ttk.Label(b, text="Desconectado", foreground=C_SUAVE)
        self.lb_con.pack(side="right")

    def _barra_archivo(self):
        """Controles de reproducción (solo se muestran con un archivo abierto)."""
        b = self.barra_arch = ttk.Frame(self.root, style="Barra.TFrame", padding=(10, 0, 10, 8))
        self.bt_play = ttk.Button(b, text="▶ Reproducir", width=13, command=self.alternar_reproduccion)
        self.bt_play.pack(side="left")
        ttk.Button(b, text="◀ 5 s", width=6,
                   command=lambda: self.ir_a(self.pos - 5 * FS_DEF)).pack(side="left", padx=(6, 0))
        ttk.Button(b, text="5 s ▶", width=6,
                   command=lambda: self.ir_a(self.pos + 5 * FS_DEF)).pack(side="left", padx=(4, 0))
        self.bt_ev_ant = ttk.Button(b, text="◀ Evento", command=lambda: self.ir_evento(-1))
        self.bt_ev_ant.pack(side="left", padx=(10, 0))
        self.bt_ev_sig = ttk.Button(b, text="Evento ▶", command=lambda: self.ir_evento(+1))
        self.bt_ev_sig.pack(side="left", padx=(4, 0))
        ttk.Label(b, text="Velocidad:").pack(side="left", padx=(12, 4))
        self.cb_vel = ttk.Combobox(b, width=4, state="readonly", values=["x1", "x2", "x5", "x10"])
        self.cb_vel.current(0)
        self.cb_vel.bind("<<ComboboxSelected>>", lambda _e: setattr(self, "vel", float(self.cb_vel.get()[1:])))
        self.cb_vel.pack(side="left")
        ttk.Button(b, text="✕ Cerrar archivo", command=self.cerrar_archivo).pack(side="right")
        self.lb_pos = ttk.Label(b, text="00:00.0 / 00:00", font=("Consolas", 10))
        self.lb_pos.pack(side="right", padx=(10, 10))
        self.sl = ttk.Scale(b, orient="horizontal", from_=0.0, to=1.0, command=self._barra_movida)
        self.sl.pack(side="left", fill="x", expand=True, padx=(12, 0))
        self.sl.bind("<ButtonPress-1>", self._barra_clic)
        self.sl.bind("<ButtonRelease-1>", lambda _e: setattr(self, "arrastrando", False))

    @staticmethod
    def _estilo_ejes(ax, fondo):
        ax.set_facecolor(fondo)
        ax.tick_params(colors=C_SUAVE, labelsize=8)
        for sp in ax.spines.values():
            sp.set_color("#334155")

    def _cuerpo(self):
        cuerpo = ttk.Frame(self.root, padding=(10, 10))
        cuerpo.pack(side="top", fill="both", expand=True)

        # --- gráfico ---
        # Tiempo real con "blitting": la grilla (fondo) se dibuja una sola vez y
        # en cada cuadro solo se redibujan el trazo y las marcas. Redibujar
        # todo 16 veces por segundo es demasiado lento para matplotlib.
        self.fig = Figure(figsize=(7.6, 4.6), dpi=100, facecolor=C_FONDO)
        self.ax = self.fig.add_axes(POS_VIVO)
        ax = self.ax
        self._estilo_ejes(ax, "black")
        ax.set_xlim(-VENTANA_S, 0.04)      # margen a la derecha: el punto mas nuevo
        ax.set_ylim(*self.ylim)            # queda dentro de la zona que se redibuja
        # Papel de ECG: cuadrito 0,04 s x 0,1 mV; cuadro grande 0,2 s x 0,5 mV
        xs = np.arange(-VENTANA_S, 0.001, 0.04)
        ys = np.arange(-10.0, 10.001, 0.1)
        fino = [[(x, -10), (x, 10)] for x in xs] + [[(-VENTANA_S, y), (0, y)] for y in ys]
        grueso = [[(x, -10), (x, 10)] for x in xs[::5]] + [[(-VENTANA_S, y), (0, y)] for y in ys[::5]]
        ax.add_collection(LineCollection(fino, colors="#5f1414", linewidths=0.4))
        ax.add_collection(LineCollection(grueso, colors="#b91c1c", linewidths=0.9))
        ax.xaxis.set_major_locator(MultipleLocator(1.0))
        ax.yaxis.set_major_locator(MultipleLocator(0.5))
        ax.set_xlabel(XLABEL_VIVO, color=C_SUAVE, fontsize=9)
        ax.set_ylabel("mV", color=C_SUAVE, fontsize=9)
        self.linea, = ax.plot([], [], color="#4ade80", linewidth=1.3, animated=True)
        self.marcas, = ax.plot([], [], "v", color=C_ROJO, markersize=6, animated=True)
        self.ev_lin, = ax.plot([], [], color=C_AMAR, linewidth=1.4, linestyle="--", animated=True)
        self.txt_aviso = ax.text(0.5, 0.5, "Sin datos", transform=ax.transAxes, ha="center", va="center",
                                 color=C_SUAVE, fontsize=16)
        # Tendencia de FC del registro (solo en modo archivo)
        self.ax_t = self.fig.add_axes(POS_TEND)
        self.ax_t.set_visible(False)
        self.cursor = None
        self.fondo = None
        self.canvas = FigureCanvasTkAgg(self.fig, master=cuerpo)
        self.canvas.mpl_connect("draw_event", self._guardar_fondo)
        self.canvas.mpl_connect("button_press_event", self._clic_grafico)
        self.canvas.get_tk_widget().pack(side="left", fill="both", expand=True)

        # --- panel de parámetros ---
        pan = tk.Frame(cuerpo, bg=C_PANEL, width=330, padx=14, pady=10)
        pan.pack(side="right", fill="y", padx=(10, 0))
        pan.pack_propagate(False)
        self.lb_estado = tk.Label(pan, text="SIN DATOS", bg=C_PANEL, fg=C_GRIS, font=("Segoe UI", 20, "bold"))
        self.lb_estado.pack(anchor="w")
        self.lb_info = tk.Label(pan, text="", bg=C_PANEL, fg=C_SUAVE, font=("Segoe UI", 9), justify="left")
        self.lb_info.pack(anchor="w", pady=(0, 8))
        self.filas = {}
        for clave, nombre, unidad, lo, hi, ref in PARAMS:
            f = tk.Frame(pan, bg=C_PANEL, pady=5)
            f.pack(fill="x")
            tk.Label(f, text=nombre, bg=C_PANEL, fg=C_CIAN, font=("Segoe UI", 11, "bold")).grid(row=0, column=0, sticky="w")
            grande = clave == "fc"
            val = tk.Label(f, text="---", bg=C_PANEL, fg=C_TEXTO,
                           font=("Segoe UI", 34 if grande else 18, "bold"))
            val.grid(row=1, column=0, sticky="w")
            tk.Label(f, text=unidad, bg=C_PANEL, fg=C_SUAVE, font=("Segoe UI", 10)).grid(row=1, column=1, sticky="sw", pady=(0, 6))
            est = tk.Label(f, text="---", bg=C_PANEL, fg=C_GRIS, font=("Segoe UI", 11, "bold"))
            est.grid(row=0, column=2, sticky="e")
            tk.Label(f, text=ref, bg=C_PANEL, fg=C_SUAVE, font=("Segoe UI", 9)).grid(row=1, column=2, sticky="e")
            f.grid_columnconfigure(2, weight=1)
            self.filas[clave] = (val, est, lo, hi)
        self.lb_stats = tk.Label(pan, text="", bg=C_PANEL, fg=C_SUAVE, font=("Consolas", 9), justify="left")
        self.lb_stats.pack(side="bottom", anchor="w")

    # ---------------------------------------------------------------- conexión
    def actualizar_equipos(self):
        self.equipos = equipos_disponibles()
        self.cb_equipo["values"] = [n for _, n in self.equipos]
        if self.equipos:
            self.cb_equipo.current(0)
        else:
            self.cb_equipo.set("(equipo no conectado)")

    def alternar_conexion(self):
        if self.fuente is not None:
            self.desconectar()
            return
        if hid is None:
            messagebox.showerror("Falta hidapi", "Instalar con:  pip install hidapi")
            return
        if not self.equipos:                        # quizás se enchufó después
            self.actualizar_equipos()
        i = self.cb_equipo.current()
        if i < 0 or not self.equipos:
            messagebox.showwarning("Equipo", "No se encontró el equipo. Revisar el cable USB y tocar ↻.")
            return
        self.conectar(self.equipos[i][0])

    def conectar(self, ruta):
        self._modo_vivo()
        self.desconectar()
        self.proto = Protocolo()
        self.fuente = FuenteHID(ruta, self.cola)
        self.fuente.start()
        self.bt_con.config(text="Desconectar")
        self.lb_con.config(text="Abriendo el equipo…", foreground=C_AMAR)

    def iniciar_demo(self, ruta):
        if ruta is None:
            ruta = DEMO_CSV if os.path.exists(DEMO_CSV) else filedialog.askopenfilename(
                title="Registro para la demo", filetypes=[("Registros de ECG", "*.csv")])
            if not ruta:
                return
        self._modo_vivo()
        self.desconectar()
        self.proto = Protocolo()
        self.fuente = FuenteDemo(ruta, self.cola, self.args.desde)
        self.fuente.start()
        self.bt_con.config(text="Desconectar")

    def desconectar(self):
        if self.fuente is not None:
            self.fuente.detener()
            self.fuente = None
        self.bt_con.config(text="Conectar")
        self.lb_con.config(text="Desconectado", foreground=C_SUAVE)

    # ---------------------------------------------------------------- grabación
    def alternar_grabacion(self):
        if self.archivo is not None:
            self.archivo.close()
            self.archivo, self.escritor = None, None
            self.bt_rec.config(text="● Grabar CSV")
            return
        carpeta = os.path.join(AQUI, "registros_pc")
        os.makedirs(carpeta, exist_ok=True)
        nombre = datetime.datetime.now().strftime("ECG_PC_%Y%m%d_%H%M%S.csv")
        self.archivo = open(os.path.join(carpeta, nombre), "w", newline="")
        self.escritor = csv.writer(self.archivo)
        self.escritor.writerow(["muestra", "tiempo_s", "ecg_mV", "fc", "rr_ms", "qrs_ms", "r_mV", "sqi", "lead_off"])
        self.bt_rec.config(text="■ Detener (" + nombre + ")")

    def _grabar(self, base, vals):
        p = self.proto.p or {k: 0 for k in CAMPOS_P}
        for i, v in enumerate(vals):
            n = base + i
            self.escritor.writerow([n, f"{n / self.proto.fs:.3f}", f"{v / self.proto.cpm:.4f}",
                                    p["fc"], p["rr"], p["qrs"], f"{p['r']:.2f}", p["sqi"], p["lead"]])

    # ---------------------------------------------------------------- archivo
    def abrir_archivo(self, ruta=None, desde_s=0.0):
        """Abre un registro de la microSD (o de la PC) para revisarlo."""
        if not ruta:
            ruta = filedialog.askopenfilename(
                title="Abrir registro (microSD del equipo o grabado en la PC)",
                initialdir=carpeta_sd() or self.carpeta,
                filetypes=[("Registros de ECG", "*.csv"), ("Todos los archivos", "*.*")])
            if not ruta:
                return
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            reg = Registro(ruta)
        except (OSError, ValueError) as e:
            messagebox.showerror("No se pudo abrir el registro", f"{os.path.basename(ruta)}:\n{e}")
            return
        finally:
            self.root.config(cursor="")
        self.carpeta = os.path.dirname(os.path.abspath(ruta))
        self._modo_archivo(reg, desde_s)

    def cerrar_archivo(self):
        self._modo_vivo()

    def _modo_archivo(self, reg, desde_s=0.0):
        self.desconectar()
        if self.archivo is not None:            # corta la grabación en la PC
            self.alternar_grabacion()
        self.modo, self.reg = "archivo", reg
        self.barra_arch.pack(side="top", fill="x", after=self.barra)
        self.bt_rec.state(["disabled"])
        hay_ev = ["!disabled"] if len(reg.eventos) else ["disabled"]
        self.bt_ev_ant.state(hay_ev)
        self.bt_ev_sig.state(hay_ev)
        self.reproduciendo = False
        self.bt_play.config(text="▶ Reproducir")
        dur = reg.n / reg.fs
        self.sl.config(from_=min(VENTANA_S, dur), to=dur)
        self.lb_con.config(text=f"Archivo: {reg.nombre}", foreground=C_CIAN)
        self.ax.set_position(POS_ARCH)
        self.ax.set_xlabel(XLABEL_ARCH, color=C_SUAVE, fontsize=9)
        self.ax_t.set_visible(True)
        self._preparar_tendencia()
        self.ylim = (-1.0, 1.5)
        self.ax.set_ylim(*self.ylim)
        self.pos = -1.0
        self.ir_a((desde_s + VENTANA_S) * reg.fs)

        r = reg.resumen
        info = [f"{reg.nombre}  —  {reg.origen}",
                f"Duración: {mmss(r['dur'])}   ·   eventos marcados: {r['eventos']}"]
        if r["fc_med"] is not None:
            info.append(f"FC media {r['fc_med']:.0f} lpm  (mín {r['fc_min']:.0f} – máx {r['fc_max']:.0f})")
        else:
            info.append("FC: sin señal confiable en el registro")
        info.append(f"Señal confiable: {r['confiable']:.0f} %   ·   latidos: {r['latidos']}")
        if r["ruido"] is not None:
            info.append(f"Índice de ruido: {r['ruido']:.1f} µV")
        self.lb_info.config(text="\n".join(info))
        self.lb_stats.config(text=("índice de ruido: variación entre\n"
                                   "muestras; comparar con igual filtro"))
        self.fondo = None                       # dibujo completo con el registro nuevo
        self._dibujar_archivo()
        self._panel_archivo()
        self.sucio = False

    def _modo_vivo(self):
        if self.modo != "archivo":
            return
        self.modo, self.reg = "vivo", None
        self.proto = Protocolo()                # no muestra un trazo viejo
        self.reproduciendo = False
        self.barra_arch.pack_forget()
        self.bt_rec.state(["!disabled"])
        self.ax_t.set_visible(False)
        self.ev_lin.set_data([], [])
        self.ax.set_position(POS_VIVO)
        self.ax.set_xlabel(XLABEL_VIVO, color=C_SUAVE, fontsize=9)
        self.lb_info.config(text="")
        self.lb_con.config(text="Desconectado", foreground=C_SUAVE)
        self.canvas.draw()

    def _preparar_tendencia(self):
        """Gráfico de abajo: FC de todo el registro, eventos y cursor."""
        reg, ax = self.reg, self.ax_t
        ax.cla()
        self._estilo_ejes(ax, "#0f172a")
        dur = reg.n / reg.fs
        t, fc = reg.tendencia()
        val = fc[np.isfinite(fc)]
        lo = min(40.0, val.min() - 5) if len(val) else 40.0
        hi = max(120.0, val.max() + 5) if len(val) else 120.0
        ax.axhspan(60, 100, color=C_VERDE, alpha=0.10, linewidth=0)      # rango normal
        ax.plot(t, fc, color=C_CIAN, linewidth=1.0)
        if len(reg.eventos):
            ax.vlines(reg.eventos / reg.fs, lo, hi, colors=C_AMAR, linewidth=1.2)
        if not len(val):
            ax.text(0.5, 0.5, "sin FC confiable en el registro", transform=ax.transAxes,
                    ha="center", va="center", color=C_SUAVE, fontsize=10)
        ax.set_xlim(0, max(dur, 1.0))
        ax.set_ylim(lo, hi)
        ax.xaxis.set_major_locator(MultipleLocator(paso_marcas(dur)))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _p: mmss(v)))
        ax.yaxis.set_major_locator(MultipleLocator(20 if hi - lo <= 140 else 40))
        ax.set_ylabel("FC [lpm]", color=C_SUAVE, fontsize=9)
        ax.set_xlabel("tendencia de FC de todo el registro  (verde: 60–100 lpm · amarillo: eventos · "
                      "clic: ir a ese momento)", color=C_SUAVE, fontsize=9)
        self.cursor = ax.axvline(0, color="white", linewidth=1.5, animated=True)

    def ir_a(self, muestra):
        """Mueve la ventana visible para que termine en 'muestra'."""
        reg = self.reg
        if reg is None:
            return
        nuevo = float(np.clip(muestra, min(VENTANA_S * reg.fs, reg.n), reg.n))
        if nuevo != self.pos:
            self.pos = nuevo
            self.sucio = True
        if not self.arrastrando:
            self.sl.set(self.pos / reg.fs)
        self.lb_pos.config(text=f"{mmss(self.pos / reg.fs, True)} / {mmss(reg.n / reg.fs)}")

    def ir_evento(self, sentido):
        """Centra en la ventana el evento anterior (-1) o siguiente (+1)."""
        reg = self.reg
        if reg is None or not len(reg.eventos):
            return
        mitad = int(VENTANA_S * reg.fs) // 2
        centro = self.pos - mitad
        if sentido > 0:
            cand = reg.eventos[reg.eventos > centro + 1]
            e = cand[0] if len(cand) else None
        else:
            cand = reg.eventos[reg.eventos < centro - 1]
            e = cand[-1] if len(cand) else None
        if e is not None:
            self.ir_a(e + mitad)

    def alternar_reproduccion(self):
        if self.reg is None:
            return
        if not self.reproduciendo and self.pos >= self.reg.n:      # al final: desde el principio
            self.ir_a(0)
        self.reproduciendo = not self.reproduciendo
        self.t_prev = time.time()
        self.bt_play.config(text="❚❚ Pausa" if self.reproduciendo else "▶ Reproducir")

    def _barra_movida(self, valor):
        """La barra cambió. Si fue el usuario (y no la reproducción), salta."""
        if self.reg is not None:
            m = float(valor) * self.reg.fs
            if abs(m - self.pos) >= 1.0:
                self.ir_a(m)

    def _barra_clic(self, e):
        self.arrastrando = True
        if "slider" not in str(self.sl.identify(e.x, e.y)):     # clic en la barra: salta ahí
            self.sl.set(self.sl.get(e.x, e.y))
            return "break"
        return None

    def _clic_grafico(self, ev):
        if self.modo == "archivo" and ev.inaxes is self.ax_t and ev.xdata is not None:
            self.ir_a(ev.xdata * self.reg.fs)

    def _avanzar(self):
        ahora = time.time()
        dt, self.t_prev = ahora - self.t_prev, ahora
        if self.reproduciendo and not self.arrastrando:
            self.ir_a(self.pos + dt * self.reg.fs * self.vel)
            if self.pos >= self.reg.n:                 # llegó al final: pausa
                self.reproduciendo = False
                self.bt_play.config(text="▶ Reproducir")

    # ---------------------------------------------------------------- ciclo
    def tick(self):
        # 1) procesar todo lo que llegó
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if self.modo == "archivo":
                    continue                       # restos de una fuente ya detenida
                if tipo == "linea":
                    r = self.proto.linea(dato)
                    if r is not None and self.escritor is not None:
                        self._grabar(*r)
                elif tipo == "estado":
                    self.lb_con.config(text=dato, foreground=C_VERDE)
                elif tipo == "error":
                    self.desconectar()
                    self.lb_con.config(text=dato, foreground=C_ROJO)
        except queue.Empty:
            pass
        # 2) dibujar
        if self.modo == "archivo":
            self._avanzar()
            if self.sucio:
                self.sucio = False
                self._dibujar_archivo()
                self._panel_archivo()
        else:
            self._dibujar_vivo()
            self._panel_vivo()
        self.root.after(REFRESCO_MS, self.tick)

    def _guardar_fondo(self, _evento):
        """Despues de cada dibujo completo (inicio, cambio de escala, cambio de
        tamano de la ventana) se guarda la imagen del fondo con la grilla."""
        self.fondo = self.canvas.copy_from_bbox(self.fig.bbox)
        self._dibujar_animados()

    def _dibujar_animados(self):
        for a in (self.linea, self.marcas, self.ev_lin):
            self.ax.draw_artist(a)
        if self.modo == "archivo" and self.cursor is not None:
            self.ax_t.draw_artist(self.cursor)

    def _escala(self, y):
        """Escala vertical con histeresis: solo cambia si el trazo se sale o si
        ocupa menos del 35 % de la altura. Devuelve True si cambio."""
        lo, hi = np.nanmin(y), np.nanmax(y)
        l0, h0 = self.ylim
        alto = h0 - l0
        if lo >= l0 and hi <= h0 and (hi - lo) >= 0.35 * alto:
            return False
        media = max(hi - lo, 1.5) * 0.62                     # al menos 3 mV de alto
        centro = round(((lo + hi) / 2) / 0.5) * 0.5          # en multiplos de 0,5 mV
        nuevo = (centro - media, centro + media)
        if abs(nuevo[0] - l0) < 0.05 and abs(nuevo[1] - h0) < 0.05:
            return False
        self.ylim = nuevo
        self.ax.set_ylim(*nuevo)
        return True

    def _trazar(self, y, fs, mx, my, ex=(), t_cursor=None):
        """Dibuja la ventana: trazo y (mV), marcas de R (mx, my), eventos ex
        (en s, relativos al borde derecho) y cursor de la tendencia."""
        nv = len(y)
        x = (np.arange(nv) - (nv - 1)) / fs
        hay = bool(np.isfinite(y).any())
        self.linea.set_data(x, y)
        self.marcas.set_data(mx, my)
        exs, eys = [], []
        for e in ex:
            exs += [e, e, np.nan]
            eys += [-100.0, 100.0, np.nan]
        self.ev_lin.set_data(exs, eys)
        if t_cursor is not None and self.cursor is not None:
            self.cursor.set_xdata([t_cursor, t_cursor])

        completo = (self.fondo is None) or (hay == self.txt_aviso.get_visible())
        if hay and self._escala(y):
            completo = True
        if completo:                                         # dibujo completo (poco frecuente)
            self.txt_aviso.set_visible(not hay)
            self.canvas.draw()
        else:                                                # blitting: solo el trazo
            self.canvas.restore_region(self.fondo)
            self._dibujar_animados()
            self.canvas.blit(self.fig.bbox)

    def _dibujar_vivo(self):
        pr = self.proto
        nv = int(VENTANA_S * pr.fs)
        y = pr.buf[-nv:] / pr.cpm
        if self.var_inv.get():
            y = -y
        xs, ys = [], []
        if np.isfinite(y).any():
            ult = (pr.siguiente or 0) - 1                    # marcas de las ondas R
            for r in pr.latidos:
                k = r - ult
                if -nv < k <= 0 and np.isfinite(y[nv - 1 + k]):
                    xs.append(k / pr.fs)
                    ys.append(y[nv - 1 + k])
        self._trazar(y, pr.fs, xs, ys)

    def _dibujar_archivo(self):
        reg = self.reg
        fin = int(self.pos)
        nv = int(VENTANA_S * reg.fs)
        i0 = fin - nv
        a = max(i0, 0)
        y = np.full(nv, np.nan)
        y[a - i0:] = reg.ecg[a:fin] / reg.cpm
        if self.var_inv.get():
            y = -y
        pk = reg.picos[(reg.picos >= a) & (reg.picos < fin)]
        pk = pk[np.isfinite(y[pk - i0])]
        ev = reg.eventos[(reg.eventos >= a) & (reg.eventos < fin)]
        self._trazar(y, reg.fs, (pk - (fin - 1)) / reg.fs, y[pk - i0],
                     (ev - (fin - 1)) / reg.fs, fin / reg.fs)

    # ---------------------------------------------------------------- panel
    @staticmethod
    def _estado_de(p):
        if p is None:
            return "SIN DATOS", C_GRIS
        if not p["med"]:
            return "APAGADO", C_GRIS
        if p["lead"]:
            return "LEAD OFF", C_ROJO
        if p["alarma"]:
            return ("FC BAJA" if p["alarma"] == 1 else "FC ALTA"), C_ROJO
        if p["sqi"]:
            return "OK", C_VERDE
        return "RUIDO", C_AMAR

    def _mostrar(self, p):
        """Estado y filas del panel. Sin señal confiable los valores son '---'."""
        txt, col = self._estado_de(p)
        self.lb_estado.config(text=txt, fg=col)
        ok = p is not None and bool(p["sqi"]) and not p["lead"] and p["med"]
        for clave, (val, est, lo, hi) in self.filas.items():
            v = p[clave] if ok else None
            if v is None:
                val.config(text="---")
                est.config(text="---", fg=C_GRIS)
                continue
            val.config(text=f"{v:.2f}" if clave == "r" else f"{v}")
            if clave == "var":
                txt, col = ("REGULAR", C_VERDE) if p["reg"] else ("IRREGULAR", C_AMAR)
            elif v < lo:
                txt, col = "BAJO", C_AMAR
            elif v > hi:
                txt, col = "ALTO", C_AMAR
            else:
                txt, col = "NORMAL", C_VERDE
            est.config(text=txt, fg=col)

    def _panel_vivo(self):
        pr = self.proto
        p = pr.p if (time.time() - pr.ultimo_dato) <= 1.5 else None
        self._mostrar(p)
        info = []
        if p is not None:
            info.append("Filtro: " + ("notch + IIR" if p["filtro"] else "FIR fase lineal"))
            info.append(("● Grabando en la SD" if p["rec"] else "SD sin grabar")
                        + ("   ·   PAUSA en el equipo" if p["pausa"] else ""))
            if not p["sqi"]:
                info.append("Calidad: señal no confiable")
            elif p["cc"]:
                info.append(f"Calidad (correlación): {p['cc']} %")
            else:
                info.append("Calidad: señal confiable")
        self.lb_info.config(text="\n".join(info))
        self.lb_stats.config(text=(f"{pr.id or 'equipo sin identificar'}\n"
                                   f"líneas OK: {pr.lineas_ok}   con error: {pr.lineas_mal}\n"
                                   f"bloques perdidos: {pr.bloques_perdidos}"))

    def _panel_archivo(self):
        self._mostrar(self.reg.parametros(int(self.pos) - 1))

    def salir(self):
        self.desconectar()
        if self.archivo is not None:
            self.archivo.close()
        self.root.destroy()


def captura(root, ruta, segundos):
    """Guarda una imagen de la ventana después de 'segundos' y cierra (para el informe)."""
    def tomar():
        from PIL import ImageGrab
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(ruta)
        print("captura:", ruta)
        root.destroy()
    root.after(int(segundos * 1000), tomar)


def main():
    ap = argparse.ArgumentParser(description="Monitor de ECG por USB (TD II, UTN FRBA)")
    ap.add_argument("--conectar", action="store_true", help="conectar directo al equipo por USB")
    ap.add_argument("--archivo", help="abrir un registro de la microSD (ECG_nnnn.CSV) o de la PC")
    ap.add_argument("--demo", nargs="?", const="", default=None,
                    help="simular el envío USB con un registro, sin la placa")
    ap.add_argument("--desde", type=float, default=0.0, help="segundo del registro donde empezar")
    ap.add_argument("--captura", help="guardar una imagen de la ventana y salir")
    ap.add_argument("--segundos", type=float, default=8.0, help="espera antes de la captura")
    args = ap.parse_args()
    if sys.platform.startswith("win"):
        try:                                   # nitidez en pantallas con escala
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    Monitor(root, args)
    if args.captura:
        captura(root, args.captura, args.segundos)
    root.mainloop()


if __name__ == "__main__":
    main()
