/**
 ******************************************************************************
 * @file    ecg_usb.h
 * @brief   Envio del ECG y de los parametros a la PC por USB (etapa ACTIVAR).
 *
 * @details El USB OTG FS del micro (PA11 = D-, PA12 = D+) funciona como
 *          dispositivo CDC (clase de comunicaciones, "puerto COM virtual"):
 *          Windows lo reconoce sin drivers como "Dispositivo serie USB
 *          (COMx)" con VID 0483 / PID 5740 (ST). La pila USB es la de ST
 *          (STM32_USB_Device_Library) generada por CubeMX; este modulo solo
 *          usa CDC_Transmit_FS() de USB_DEVICE/App/usbd_cdc_if.c.
 *
 *          Protocolo: texto ASCII, una linea por mensaje, campos separados
 *          por comas y terminada en CR LF (se puede ver con cualquier
 *          terminal serie). Cada 100 ms (un bloque de procesamiento) llegan:
 *          @verbatim
 *          E,<base>,<v0>,<v1>,...,<v24>
 *              25 muestras de ECG filtrado (counts, 250 Hz; 1365 counts = 1 mV).
 *              base = indice absoluto de v0: si salta, se perdieron bloques.
 *          P,<fc>,<rr>,<qrs>,<r>,<var>,<reg>,<sqi>,<cc>,<lead>,<med>,<pausa>,<rec>,<alarma>,<filtro>
 *              Parametros de la pantalla:
 *              fc [lpm], rr [ms], qrs [ms], r [centesimas de mV], var [%],
 *              reg (1 = regular), sqi (1 = senal confiable), cc (correlacion x100),
 *              lead (1 = electrodo suelto), med (1 = midiendo), pausa (1 = trazo
 *              congelado), rec (1 = grabando en SD), alarma (0 = no, 1 = FC baja,
 *              2 = FC alta), filtro (0 = FIR, 1 = notch + IIR).
 *          B,<r>
 *              Latido valido nuevo: indice absoluto de la onda R.
 *          I,ECG_TD2,<version>,<fs>,<counts_por_mV>
 *              Identificacion, cada 2 s: la PC sabe que equipo es y su escala.
 *          @endverbatim
 *          Solo se transmite mientras la PC tiene el USB configurado. Si la
 *          PC no lee (puerto cerrado), el mensaje se descarta a los 20 ms:
 *          el USB nunca frena la adquisicion, la pantalla ni la SD.
 *
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#ifndef ECG_USB_H
#define ECG_USB_H

#include "ecg_config.h"

/** Version del protocolo (campo 3 de la linea I). */
#define ECG_USB_PROTO_VERSION   1u

/**
 * @brief  Crea el StreamBuffer por el que llegan los bloques de la tarea DSP.
 * @note   Llamar entre osKernelInitialize() y osKernelStart().
 */
void ECG_USB_CreateQueue(void);

/** @brief Crea la tarea de transmision USB (prioridad ECG_USB_TASK_PRIO). */
void ECG_USB_Start(void);

/**
 * @brief  Envia un bloque a la tarea USB sin bloquear (lo llama la tarea DSP).
 * @param  msg  Bloque con su indice absoluto. Si la cola esta llena se descarta.
 */
void ECG_USB_Push(const ecg_msg_t *msg);

/** @return 1 si la PC reconocio y configuro el dispositivo USB. */
uint8_t ECG_USB_Connected(void);

/* ---- Variables de diagnostico (para Live Expressions) ---- */
extern volatile uint32_t usb_tx_blocks;   /**< Bloques enviados a la PC.               */
extern volatile uint32_t usb_drop_count;  /**< Bloques descartados (PC sin leer).      */

#endif /* ECG_USB_H */
