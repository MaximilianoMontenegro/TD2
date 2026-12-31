/**
 ******************************************************************************
 * @file    ecg_usb.h
 * @brief   Envio del ECG y de los parametros a la PC por USB (etapa ACTIVAR).
 *
 * @details El USB OTG FS del micro (PA11 = D-, PA12 = D+) funciona como
 *          dispositivo HID (Human Interface Device) definido por el
 *          fabricante: Windows lo reconoce sin drivers y sin crear un puerto
 *          COM, con VID 0483 / PID 5750 (ST). La pila USB es la de ST
 *          (STM32_USB_Device_Library, clase CustomHID) generada por CubeMX;
 *          el descriptor de reporte esta en
 *          USB_DEVICE/App/usbd_custom_hid_if.c y este modulo solo usa
 *          USBD_CUSTOM_HID_SendReport().
 *
 *          Reporte (64 bytes, la PC consulta el endpoint cada 1 ms):
 *          @verbatim
 *          byte 0      cantidad de bytes de texto validos (1 a 62)
 *          byte 1      numero de reporte (0 a 255, ciclico): si salta, se
 *                      perdio un reporte y la linea en curso se descarta
 *          bytes 2-63  texto; lo que sobra va en cero
 *          @endverbatim
 *
 *          Protocolo: el texto de los reportes consecutivos forma lineas
 *          ASCII, una por mensaje, con campos separados por comas y
 *          terminadas en CR LF. Cada 100 ms (un bloque de procesamiento)
 *          llegan, en 3 a 6 reportes:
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
 *          PC no lee, el mensaje se descarta a los 20 ms:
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

/** Tamano del reporte HID (maximo de USB Full Speed) y texto que lleva. */
#define ECG_USB_REPORT_LEN     64u
#define ECG_USB_REPORT_DATA    (ECG_USB_REPORT_LEN - 2u)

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
