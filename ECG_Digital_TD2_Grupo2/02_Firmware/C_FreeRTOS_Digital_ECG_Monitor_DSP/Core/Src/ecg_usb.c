/**
 ******************************************************************************
 * @file    ecg_usb.c
 * @brief   Tarea de transmision a la PC por USB HID (ver ecg_usb.h).
 *
 * @details El texto de cada bloque se reparte en reportes HID de 64 bytes.
 *          Doble buffer: USBD_CUSTOM_HID_SendReport() no copia los datos, los
 *          envia desde el buffer recibido cuando la PC consulta el endpoint.
 *          Por eso el reporte siguiente se arma en el OTRO buffer, y solo se
 *          alterna cuando un envio fue aceptado.
 *
 *          No usa sprintf (no es reentrante en newlib y ya lo usa la tarea
 *          de registro): los numeros se convierten a texto a mano.
 *
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#include "ecg_usb.h"
#include "ecg_qrs.h"
#include "ecg_dsp.h"
#include "ecg_menu.h"
#include "ecg_logger.h"
#include "usbd_customhid.h"
#include "FreeRTOS.h"
#include "stream_buffer.h"
#include "task.h"
#include <string.h>

/* ---------------------------------------------------------------------------
 * Configuracion
 * ------------------------------------------------------------------------- */
#define USB_QUEUE_MSGS      8u     /**< Capacidad de la cola en bloques (800 ms). */
#define USB_BUF_LEN       400u     /**< Peor caso de un mensaje: ~330 caracteres. */
#define USB_TX_TIMEOUT_MS  20u     /**< Espera maxima a que la PC lea un reporte. */
#define USB_ID_EVERY       20u     /**< Linea I cada 20 bloques = 2 s.            */
#define USB_WAIT_MS       500u     /**< Espera maxima de un bloque.               */

/* ---------------------------------------------------------------------------
 * Variables
 * ------------------------------------------------------------------------- */
volatile uint32_t usb_tx_blocks  = 0u;
volatile uint32_t usb_drop_count = 0u;

extern USBD_HandleTypeDef hUsbDeviceFS;        /* definido en usb_device.c (CubeMX) */
static StreamBufferHandle_t s_stream = NULL;    /**< DSP -> USB. */

/* ---------------------------------------------------------------------------
 * Texto sin printf
 * ------------------------------------------------------------------------- */

/** @brief Agrega un entero con signo en decimal; devuelve el nuevo final. */
static char *put_int(char *w, int32_t v)
{
    char    t[11];
    uint8_t n = 0u;
    uint32_t u;
    if (v < 0) { *w++ = '-'; u = (uint32_t)(-v); } else { u = (uint32_t)v; }
    do { t[n++] = (char)('0' + (u % 10u)); u /= 10u; } while ((u != 0u) && (n < sizeof(t)));
    while (n != 0u) { *w++ = t[--n]; }
    return w;
}

/** @brief Agrega ",<v>". */
static char *put_field(char *w, int32_t v)
{
    *w++ = ',';
    return put_int(w, v);
}

/** @brief Agrega una cadena constante. */
static char *put_str(char *w, const char *s)
{
    while (*s != '\0') { *w++ = *s++; }
    return w;
}

/** @brief Cierra la linea con CR LF. */
static char *put_eol(char *w)
{
    *w++ = '\r';
    *w++ = '\n';
    return w;
}

/**
 * @brief  Arma el mensaje de un bloque: [I], E, [B] y P.
 * @param  w        Destino (USB_BUF_LEN bytes).
 * @param  m        Bloque de muestras.
 * @param  with_id  1 = agregar la linea de identificacion.
 * @param  beat     1 = hay un latido valido nuevo en r_abs.
 * @param  r_abs    Indice absoluto de la onda R.
 * @return Cantidad de bytes escritos.
 */
static uint16_t ECG_USB_Format(char *w, const ecg_msg_t *m, uint8_t with_id,
                               uint8_t beat, uint32_t r_abs)
{
    char *p = w;

    if (with_id != 0u)
    {
        p = put_str(p, "I,ECG_TD2");
        p = put_field(p, (int32_t)ECG_USB_PROTO_VERSION);
        p = put_field(p, (int32_t)ECG_FS_HZ);
        p = put_field(p, (int32_t)ECG_COUNTS_PER_MV);
        p = put_eol(p);
    }

    /* E: muestras */
    *p++ = 'E';
    p = put_field(p, (int32_t)m->base);
    for (uint16_t i = 0u; i < ECG_BLOCK_LEN; i++) { p = put_field(p, m->s[i]); }
    p = put_eol(p);

    /* B: latido */
    if (beat != 0u)
    {
        *p++ = 'B';
        p = put_field(p, (int32_t)r_abs);
        p = put_eol(p);
    }

    /* P: parametros (los mismos que muestra la pantalla) */
    *p++ = 'P';
    p = put_field(p, ecg_bpm);
    p = put_field(p, ecg_rr_ms);
    p = put_field(p, ecg_qrs_ms);
    p = put_field(p, (int32_t)((ecg_r_mv * 100.0f) + 0.5f));
    p = put_field(p, ecg_rr_var_pct);
    p = put_field(p, ecg_regular);
    p = put_field(p, ecg_sqi_ok);
    p = put_field(p, ecg_sqi_cc);
    p = put_field(p, ecg_lead_status);
    p = put_field(p, ECG_Menu_Measuring());
    p = put_field(p, ECG_Menu_Paused());
    p = put_field(p, sd_logging_ok);
    p = put_field(p, ECG_Menu_Alarm());
    p = put_field(p, ECG_Menu_FilterIir());
    p = put_eol(p);

    return (uint16_t)(p - w);
}

/**
 * @brief  Envia un texto a la PC repartido en reportes HID.
 *
 * Cada reporte espera a que la PC haya leido el anterior: se reintenta cada
 * 1 ms hasta USB_TX_TIMEOUT_MS. El numero de reporte avanza aunque el envio
 * falle, asi la PC detecta el corte y descarta la linea incompleta.
 *
 * @param  txt  Texto a enviar (se copia al reporte).
 * @param  len  Cantidad de bytes.
 * @return 1 si se enviaron todos los reportes, 0 si la PC no los lee.
 */
static uint8_t ECG_USB_Send(const char *txt, uint16_t len)
{
    static uint8_t rep[2][ECG_USB_REPORT_LEN];
    static uint8_t cur = 0u;           /* buffer libre para armar el reporte */
    static uint8_t seq = 0u;           /* numero de reporte (0..255, ciclico) */

    while (len != 0u)
    {
        uint8_t *r = rep[cur];
        uint16_t n = (len > ECG_USB_REPORT_DATA) ? ECG_USB_REPORT_DATA : len;

        r[0] = (uint8_t)n;
        r[1] = seq++;
        (void)memcpy(&r[2], txt, n);
        (void)memset(&r[2u + n], 0, ECG_USB_REPORT_DATA - n);

        TickType_t t0 = xTaskGetTickCount();
        uint8_t    st = USBD_BUSY;
        while ((ECG_USB_Connected() != 0u) &&
               ((xTaskGetTickCount() - t0) < pdMS_TO_TICKS(USB_TX_TIMEOUT_MS)))
        {
            st = USBD_CUSTOM_HID_SendReport(&hUsbDeviceFS, r, ECG_USB_REPORT_LEN);
            if (st == USBD_OK) { break; }
            vTaskDelay(pdMS_TO_TICKS(1));
        }
        if (st != USBD_OK) { return 0u; }

        cur ^= 1u;                     /* el enviado queda "en vuelo"; se usa el otro */
        txt += n;
        len -= n;
    }
    return 1u;
}

/**
 * @brief  Cuerpo de la tarea USB (no retorna).
 * @param  argument  No usado.
 */
static void ECG_USB_Task(void *argument)
{
    static char      buf[USB_BUF_LEN];
    static ecg_msg_t msg;
    uint32_t nblk = 0u;
    uint32_t seen_seq = ecg_beat_seq;
    (void)argument;

    for (;;)
    {
        if (xStreamBufferReceive(s_stream, &msg, sizeof(msg), pdMS_TO_TICKS(USB_WAIT_MS)) != sizeof(msg))
        {
            continue;
        }

        /* Latido valido nuevo (mismo mecanismo que la pantalla). */
        uint8_t  beat = 0u;
        uint32_t r_abs = 0u;
        uint32_t seq = ecg_beat_seq;
        if (seq != seen_seq)
        {
            seen_seq = seq;
            __DMB();                      /* leer la posicion despues del contador */
            r_abs = ecg_beat_r_abs;
            beat  = 1u;
        }

        if (ECG_USB_Connected() == 0u) { nblk = 0u; continue; }   /* sin PC: nada que hacer */

        uint16_t len = ECG_USB_Format(buf, &msg, (uint8_t)((nblk % USB_ID_EVERY) == 0u),
                                      beat, r_abs);
        nblk++;

        if (ECG_USB_Send(buf, len) != 0u) { usb_tx_blocks++; }
        else                              { usb_drop_count++; }   /* PC sin leer: se descarta */
    }
}

/* ---------------------------------------------------------------------------
 * Funciones publicas
 * ------------------------------------------------------------------------- */
void ECG_USB_CreateQueue(void)
{
    s_stream = xStreamBufferCreate(sizeof(ecg_msg_t) * USB_QUEUE_MSGS, sizeof(ecg_msg_t));
    configASSERT(s_stream != NULL);
}

void ECG_USB_Start(void)
{
    configASSERT(xTaskCreate(ECG_USB_Task, "USB", ECG_USB_TASK_STACK, NULL,
                             ECG_USB_TASK_PRIO, NULL) == pdPASS);
}

void ECG_USB_Push(const ecg_msg_t *msg)
{
    if ((s_stream != NULL) &&
        (xStreamBufferSpacesAvailable(s_stream) >= sizeof(ecg_msg_t)))
    {
        (void)xStreamBufferSend(s_stream, msg, sizeof(ecg_msg_t), 0u);
    }
}

uint8_t ECG_USB_Connected(void)
{
    /* CONFIGURED = la PC termino de enumerar el dispositivo. pClassData se
       crea en ese momento: sin el, no se pueden enviar reportes. */
    return ((hUsbDeviceFS.dev_state == USBD_STATE_CONFIGURED) &&
            (hUsbDeviceFS.pClassData != NULL)) ? 1u : 0u;
}
