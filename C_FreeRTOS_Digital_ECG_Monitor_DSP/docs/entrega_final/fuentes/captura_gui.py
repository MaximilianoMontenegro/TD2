"""Envoltorio: ejecuta la GUI con la ventana siempre al frente y verifica la captura."""
import sys, os
sys.path.insert(0, r"C:/Users/facundo/STM32CubeIDE/workspace_1.19.0/C_FreeRTOS_Digital_ECG_Monitor_DSP/docs/interfaz_usb")
os.chdir(r"C:/Users/facundo/STM32CubeIDE/workspace_1.19.0/C_FreeRTOS_Digital_ECG_Monitor_DSP/docs/interfaz_usb")
import ecg_monitor_usb as m
import numpy as np
from PIL import Image

def captura(root, ruta, segundos):
    root.attributes("-topmost", True)
    def subir():
        root.lift(); root.attributes("-topmost", True)
    root.after(200, subir)
    def tomar():
        subir(); root.update()
        from PIL import ImageGrab
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
        im = ImageGrab.grab(bbox=(x, y, x + w, y + h))
        a = np.asarray(im.convert("L"), dtype=float)
        oscuro = (a < 60).mean()
        if oscuro < 0.5:
            print("CAPTURA DESCARTADA (no parece la GUI): oscuro =", round(oscuro, 2))
        else:
            im.save(ruta); print("captura ok:", os.path.basename(ruta), "oscuro =", round(oscuro, 2))
        root.destroy()
    root.after(int(segundos * 1000), tomar)
m.captura = captura
m.main()
