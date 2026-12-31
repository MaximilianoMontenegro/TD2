from dib import *

# ============================================================ 1. Hardware
fig, ax = lienzo(16, 9.4, 11)
caja(ax, 0.2, 5.2, 2.3, 2.4, "Electrodos\nRA (rojo)\nLA (amarillo)\nRL (verde)", "roj", 10, titulo="Paciente")
caja(ax, 3.1, 4.6, 3.2, 3.6, "Amplificador de\ninstrumentación\nFiltro 0,5–40 Hz\nGanancia ≈ 1100\nRLD (pierna derecha)\nDetección leads-off", "ana", 9.5,
     titulo="Módulo AD8232")
flecha(ax, (2.5, 6.4), (3.1, 6.4), "ECG\n≈1 mV", off=(0, 0.45))

# MCU
caja(ax, 7.0, 1.9, 4.6, 6.9, "", "mcu", titulo="NUCLEO-F446RE", ttam=12)
ax.text(9.3, 8.25, "STM32F446RE · Cortex-M4F · 84 MHz\nFreeRTOS + CMSIS-DSP", ha="center", va="top", fontsize=9)
bl = [("ADC1 IN10 (PC0) · 12 bits\nTIM3 2 kHz + DMA2", 6.6), ("GPIO: LO+ PC10 · LO− PC11\nSDN PC12", 5.65),
      ("Bus paralelo 8080 (8 bits)\nPA/PB/PC + RD WR RS CS RST", 4.7), ("SPI1 (PA5/6/7) · CS PB6", 3.85),
      ("USB OTG FS · PA11 D− / PA12 D+", 3.0), ("GPIO PB15 · PB14 · PB2 · PB1", 2.15)]
for t, y in bl:
    caja(ax, 7.2, y - 0.0, 4.2, 0.72, t, "bla", 8.6, r=0.05, lw=1)
flecha(ax, (6.3, 6.95), (7.2, 6.95), "OUTPUT\n0–3,3 V", off=(0, 0.42), tam=8)
flecha(ax, (6.3, 5.95), (7.2, 5.95), col="#7F7F7F")
flecha(ax, (7.2, 5.8), (6.3, 5.8), col="#7F7F7F")
ax.text(6.75, 5.45, "LO±, SDN", ha="center", fontsize=8)

# Salidas
caja(ax, 12.4, 4.55, 3.4, 1.1, "Pantalla TFT 2,4\" ILI9341\n240 × 320, RGB565", "out", 9.2)
caja(ax, 12.4, 3.65, 3.4, 0.8, "Lector microSD (FAT32)", "out", 9.2)
ax.add_patch(FancyBboxPatch((12.25, 3.5), 3.7, 2.35, boxstyle="round,pad=0,rounding_size=0.08", fc="none",
                            ec="#C55A11", lw=1, ls="--", zorder=1))
ax.text(14.1, 5.95, "Shield TFT con microSD", ha="center", fontsize=8.5, color="#C55A11", style="italic")
flecha(ax, (11.4, 5.05), (12.4, 5.05))
flecha(ax, (11.4, 4.2), (12.4, 4.05))
ax.text(11.9, 3.75, "SPI 10,5 MHz", ha="center", fontsize=7.8)
caja(ax, 12.4, 2.6, 3.4, 0.8, "PC: interfaz Python\n(ECG en vivo, archivos)", "pc", 9.2)
flecha(ax, (11.4, 3.35), (12.4, 3.0), estilo="<|-|>")
ax.text(11.9, 2.75, "USB HID", ha="center", fontsize=7.8)
caja(ax, 12.4, 1.3, 3.4, 1.0, "Teclado de membrana 1×4\nAPAGAR · PAUSA · PLAY · MENÚ", "ama", 9)
flecha(ax, (12.4, 1.8), (11.4, 2.45))

# ST-LINK y alimentación
caja(ax, 7.0, 0.1, 4.6, 1.4, "ST-LINK/V2-1 integrado: SWD (grabación y depuración)\nVCP USART2 921 600 baud · MCO 8 MHz (HSE)\nAlimentación 5 V por USB → 3,3 V", "pc", 8.6)
flecha(ax, (9.3, 1.5), (9.3, 1.9), estilo="<|-|>")
caja(ax, 3.1, 0.3, 3.2, 1.0, "PC de desarrollo\nSTM32CubeIDE", "pc", 9)
flecha(ax, (6.3, 0.8), (7.0, 0.8), "USB", off=(0, 0.2), tam=8, estilo="<|-|>")
linea(ax, [(4.7, 4.6), (4.7, 3.35), (7.0, 3.35)], col="#7F7F7F", ls="--", flecha_fin=False)
ax.text(4.75, 3.55, "3,3 V / GND desde la Nucleo", fontsize=8, color="#555")
guardar(fig, "sistema_bloques.png")

# ============================================================ 2. Software
fig, ax = lienzo(16, 9.9, 11)
for x, t, col in ((0.15, "ESCRUTAR (entradas)", "ana"), (5.35, "PROCESAR", "mcu"), (10.55, "ACTIVAR (salidas)", "out")):
    caja(ax, x, 0.15, 5.1, 9.65, "", col, alpha=0.35, lw=1)
    ax.text(x + 2.55, 9.55, t, ha="center", va="center", fontsize=12, fontweight="bold", color=C[col][1])
caja(ax, 0.45, 7.25, 4.5, 1.15, "Tarea TECLADO (prio 32) · cada 10 ms\nantirrebote 30 ms · repetición 600/150 ms\n→ cola de 8 eventos (tecla + PRESS/REPEAT)", "rtos", 8.8)
caja(ax, 0.45, 5.55, 4.5, 1.2, "TIM3 (2 kHz, TRGO) → ADC1 (PC0)\n→ DMA2 Stream0 circular\nbuffer de 400 muestras (2 mitades)", "bla", 9)
caja(ax, 0.45, 3.85, 4.5, 1.2, "Interrupción del DMA (prioridad 5)\nmitad / buffer completo cada 100 ms\nxTaskNotifyFromISR(bit 1 / bit 2)", "bla", 9)
flecha(ax, (2.7, 5.55), (2.7, 5.05))
caja(ax, 0.45, 2.3, 4.5, 1.0, "Pines LO+ (PC10) / LO− (PC11)\nelectrodo suelto = 1", "bla", 9)
caja(ax, 0.45, 0.45, 4.5, 1.3, "Entradas físicas: electrodos → AD8232,\nteclado de membrana 1×4", "ana", 9)

caja(ax, 5.65, 3.9, 4.5, 4.5, "", "rtos", titulo="Tarea DSP (prioridad 40)")
ax.text(5.85, 7.75, "1. Espera la notificación del DMA\n2. Lee LO± (si hay electrodo suelto:\n    filtros a cero, bloque en 0)\n3. Promedio 8:1 → 25 muestras a 250 Hz\n4. Pasa-altos 0,5 Hz\n5. FIR 43 Hz  o  notch 50 + IIR 40\n6. Pasa-banda 5–15 Hz + detector QRS\n    (Pan-Tompkins / Hamilton) + SQI\n7. float → int16 y envío del bloque",
        ha="left", va="top", fontsize=9, linespacing=1.3)
flecha(ax, (4.95, 4.45), (5.65, 4.45), "notifica", off=(0, 0.2), tam=8)
flecha(ax, (4.95, 2.8), (6.3, 3.9), col="#7F7F7F")
caja(ax, 5.65, 0.45, 4.5, 2.75, "Variables publicadas (volatile)\necg_bpm · ecg_rr_ms · ecg_qrs_ms\necg_r_mv · ecg_rr_var_pct · ecg_sqi_ok\nposición de R → __DMB() → contador\n\nlas leen PANTALLA, USB y REGISTRO", "ama", 8.8)
flecha(ax, (7.9, 3.9), (7.9, 3.2), col="#7030A0")

caja(ax, 10.75, 7.2, 4.7, 1.2, "Tarea PANTALLA (prio 24, defaultTask)\nentrada: StreamBuffer de 8 bloques\nanillo 2 s · modo latido · panel · menú", "rtos", 8.6)
caja(ax, 10.75, 5.5, 4.7, 1.2, "Tarea USB (prio 20)\nentrada: StreamBuffer de 8 bloques\nlíneas E/P/B/I · reportes HID 64 B", "rtos", 8.6)
caja(ax, 10.75, 3.8, 4.7, 1.2, "Tarea REGISTRO SD (prio 16)\nentrada: StreamBuffer de 4 bloques\nECG_nnnn.CSV · FatFs · f_sync ~1 s", "rtos", 8.6)
caja(ax, 10.75, 2.3, 4.7, 0.95, "UART2 921 600 baud (Serial Plotter)\nenvío directo desde la tarea DSP", "bla", 8.6)
caja(ax, 10.75, 0.45, 4.7, 1.3, "Salidas físicas: LCD ILI9341,\nUSB HID a la PC, microSD, ST-LINK VCP", "out", 9)
flecha(ax, (10.15, 7.8), (10.75, 7.8)); flecha(ax, (10.15, 6.1), (10.75, 6.1))
flecha(ax, (10.15, 4.4), (10.75, 4.4)); flecha(ax, (10.15, 4.1), (10.75, 2.8))
linea(ax, [(2.7, 8.4), (2.7, 8.95), (13.1, 8.95), (13.1, 8.4)], col="#BF8F00", ls="--")
ax.text(7.9, 9.07, "eventos de teclado → la tarea de pantalla los pasa a la máquina de estados del menú", fontsize=8.3, color="#7F6000", ha="center")
guardar(fig, "software_arq.png")

# ============================================================ 3. Cadena DSP
fig, ax = lienzo(16, 6.4, 11)
caja(ax, 0.1, 3.6, 1.9, 1.4, "ADC 12 bits\n2 kHz\n200 muestras\n/ 100 ms", "ana", 9)
caja(ax, 2.5, 3.6, 2.0, 1.4, "Promedio 8:1\n(decimación)\n→ 250 Hz\n25 muestras", "mcu", 9)
caja(ax, 5.0, 3.6, 1.7, 1.4, "Resta\ncontinua\n− 2048\n(Vs/2)", "mcu", 9)
caja(ax, 7.2, 3.6, 2.2, 1.4, "Pasa-altos\nButterworth 2.º\n0,5 Hz (DF2T)\n+ pre-carga", "mcu", 9)
flecha(ax, (2.0, 4.3), (2.5, 4.3)); flecha(ax, (4.5, 4.3), (5.0, 4.3)); flecha(ax, (6.7, 4.3), (7.2, 4.3))
caja(ax, 10.1, 4.6, 2.6, 1.3, "FIR fase lineal\n83 coef. Hamming\nfc 43 Hz (retardo 164 ms)", "mcu", 8.8)
caja(ax, 10.1, 2.7, 2.6, 1.3, "Notch 50 Hz (Q = 8)\n+ Butterworth 4.º\n40 Hz (IIR, DF1)", "mcu", 8.8)
flecha(ax, (9.4, 4.5), (10.1, 5.25), "menú\nFILTRO", off=(-0.05, 0.3), tam=7.8)
flecha(ax, (9.4, 4.1), (10.1, 3.35))
caja(ax, 13.3, 3.6, 2.5, 1.4, "ECG filtrado\nint16 (counts)\n1 mV ≈ 1365", "out", 9)
flecha(ax, (12.7, 5.25), (13.3, 4.5)); flecha(ax, (12.7, 3.35), (13.3, 4.1))
ax.text(14.55, 5.35, "Pantalla · SD · USB · UART", ha="center", fontsize=8.8, color="#C55A11", fontweight="bold")
caja(ax, 10.1, 0.35, 2.6, 1.6, "Pasa-banda\n5–15 Hz\n(f0 8,66 Hz, Q 0,866)\nsolo detección", "rtos", 8.8)
linea(ax, [(14.55, 3.6), (14.55, 2.35), (11.4, 2.35), (11.4, 1.95)], col="#7030A0")
caja(ax, 5.0, 0.35, 4.4, 1.6, "Derivada 5 puntos → cuadrado → ventana\n150 ms → raíz (RMS) → umbral adaptativo\n→ reglas (refractario, onda T, searchback,\nartefacto, saturación) → latido", "rtos", 8.6)
flecha(ax, (10.1, 1.15), (9.4, 1.15))
caja(ax, 0.1, 0.35, 4.4, 1.6, "R-R, FC, QRS, R, VAR\nSQI de Orphanidou\n(FC 40–180, RRmáx/RRmín < 2,2,\ncorrelación con plantilla > 0,66)", "ama", 8.6)
flecha(ax, (5.0, 1.15), (4.5, 1.15))
ax.text(8.0, 6.1, "Camino de la señal (lo que se ve)", fontsize=10.5, fontweight="bold", color="#2F5496", ha="center")
ax.text(8.0, 2.3, "Camino de detección (lo que se mide)", fontsize=10.5, fontweight="bold", color="#7030A0", ha="center")
guardar(fig, "dsp_cadena.png")
