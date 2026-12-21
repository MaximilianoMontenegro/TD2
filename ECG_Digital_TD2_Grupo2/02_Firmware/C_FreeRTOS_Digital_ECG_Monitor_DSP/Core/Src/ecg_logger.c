/**
 ******************************************************************************
 * @file    ecg_logger.c
 * @brief   Tarea de registro del ECG en microSD (CSV sobre FatFs).
 *
 * @details Maquina de estados de la tarea:
 *          @verbatim
 *          CERRADO --(medicion encendida y "GRABAR = SI")--> abre ECG_nnnn.CSV --> GRABANDO
 *          GRABANDO --(APAGAR o "GRABAR = NO")--> f_close --> CERRADO
 *          @endverbatim
 *          Cada vez que se enciende la medicion se crea un archivo nuevo. Al
 *          apagarla el archivo se cierra y la tarjeta se puede retirar.
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#include "ecg_logger.h"
#include "ecg_qrs.h"
#include "ecg_menu.h"
#include "fatfs.h"
#include "cmsis_os.h"
#include "FreeRTOS.h"
#include "stream_buffer.h"
#include "task.h"
#include <stdio.h>

/* ---------------------------------------------------------------------------
 * Configuracion
 * ------------------------------------------------------------------------- */
#define LOG_LINE_MAX      52u    /**< Peor caso de una fila del CSV [caracteres]. */
#define LOG_SYNC_BLOCKS   10u    /**< f_sync cada 10 bloques = ~1 s.              */
#define LOG_QUEUE_BLOCKS   4u    /**< Capacidad de la cola en bloques (400 ms).   */
#define LOG_RETRY_MS    2000u    /**< Reintento de montaje si no hay tarjeta.     */
#define LOG_WAIT_MS      200u    /**< Espera maxima de un bloque antes de revisar
                                      el estado pedido por el menu.             */
#define LOG_MAX_FILES   9999u    /**< ECG_0001.CSV ... ECG_9999.CSV.              */
#define LOG_ERR_RESET      5u    /**< Escrituras fallidas seguidas para remontar. */

/* ---------------------------------------------------------------------------
 * Variables
 * ------------------------------------------------------------------------- */
volatile uint8_t  sd_logging_ok   = 0u;
volatile int      sd_fresult      = 0;
volatile uint32_t sd_write_errors = 0u;
volatile uint16_t sd_file_num     = 0u;
volatile uint32_t sd_rec_samples  = 0u;
volatile uint16_t sd_events       = 0u;

static StreamBufferHandle_t s_stream = NULL;   /**< DSP -> registro. */
static FIL                  s_file;            /**< Archivo abierto.  */

/* ---------------------------------------------------------------------------
 * Funciones privadas
 * ------------------------------------------------------------------------- */

/**
 * @brief  Crea el proximo archivo libre ECG_nnnn.CSV y escribe el encabezado.
 * @return FR_OK si quedo abierto.
 * @details FA_CREATE_NEW falla con FR_EXIST si el nombre ya esta usado: asi
 *          nunca se pisa un registro anterior. La busqueda arranca en el
 *          numero siguiente al ultimo usado.
 */
static FRESULT ECG_Logger_OpenNext(void)
{
    static const char header[] = "muestra,ecg,bpm,rr_ms,qrs_ms,r_mv,sqi,evento\r\n";
    static char fname[13];   /* "ECG_0001.CSV" + '\0' (formato 8.3, sin LFN) */
    FRESULT r = FR_EXIST;
    UINT bw;

    for (uint16_t k = (uint16_t)(sd_file_num + 1u); k <= LOG_MAX_FILES; k++)
    {
        (void)sprintf(fname, "ECG_%04u.CSV", (unsigned)k);
        r = f_open(&s_file, fname, FA_CREATE_NEW | FA_WRITE);
        if (r != FR_EXIST) { if (r == FR_OK) { sd_file_num = k; } break; }
    }
    if (r == FR_OK)
    {
        r = f_write(&s_file, header, sizeof(header) - 1u, &bw);
        (void)f_sync(&s_file);
    }
    return r;
}

/**
 * @brief  Cuerpo de la tarea de registro (no retorna).
 * @param  argument  No usado.
 */
static void ECG_Logger_Task(void *argument)
{
    static char line[ECG_BLOCK_LEN * LOG_LINE_MAX];
    int16_t  block[ECG_BLOCK_LEN];
    UINT     bw;
    uint8_t  mounted = 0u, open = 0u, sync_div = 0u, err_run = 0u;
    uint32_t idx = 0u, marks_seen = 0u;
    (void)argument;

    for (;;)
    {
        uint8_t want = (uint8_t)((ECG_Menu_Recording() != 0u) && (ECG_Menu_Measuring() != 0u));

        /* ---- abrir un archivo nuevo ---- */
        if ((want != 0u) && (open == 0u))
        {
            if (mounted == 0u)
            {
                sd_fresult = f_mount(&USERFatFS, USERPath, 1);
                mounted = (sd_fresult == FR_OK) ? 1u : 0u;
            }
            if (mounted != 0u)
            {
                sd_fresult = ECG_Logger_OpenNext();
            }
            if ((mounted == 0u) || (sd_fresult != FR_OK))
            {
                /* Sin tarjeta o error: se desmonta y se reintenta en 2 s. */
                (void)f_mount(NULL, USERPath, 0);
                mounted = 0u;
                osDelay(LOG_RETRY_MS);
                continue;
            }
            open = 1u; idx = 0u; sync_div = 0u;
            sd_rec_samples = 0u; sd_events = 0u;
            marks_seen = ECG_Menu_MarkCount();
            (void)xStreamBufferReset(s_stream);    /* el archivo arranca limpio */
            sd_logging_ok = 1u;
        }
        /* ---- cerrar el archivo (APAGAR o GRABAR = NO) ---- */
        else if ((want == 0u) && (open != 0u))
        {
            sd_fresult = f_close(&s_file);
            open = 0u;
            sd_logging_ok = 0u;
        }

        size_t n = xStreamBufferReceive(s_stream, block, sizeof(block), pdMS_TO_TICKS(LOG_WAIT_MS));
        if ((n != sizeof(block)) || (open == 0u)) { continue; }

        /* Evento marcado desde el menu: se anota en la primera fila del bloque. */
        uint32_t marks = ECG_Menu_MarkCount();
        uint8_t  evento = (marks != marks_seen) ? 1u : 0u;
        if (evento != 0u) { marks_seen = marks; sd_events++; }

        /* 25 filas de texto en RAM y una sola escritura por bloque. */
        char *w = line;
        for (uint16_t i = 0u; i < ECG_BLOCK_LEN; i++)
        {
            w += sprintf(w, "%lu,%d,%u,%u,%u,%.2f,%u,%u\r\n",
                         (unsigned long)(idx++), block[i],
                         ecg_bpm, ecg_rr_ms, ecg_qrs_ms, ecg_r_mv, ecg_sqi_ok,
                         (i == 0u) ? evento : 0u);
        }
        sd_rec_samples = idx;

        UINT len = (UINT)(w - line);
        if ((f_write(&s_file, line, len, &bw) != FR_OK) || (bw != len))
        {
            sd_write_errors++;
            /* Varias fallas seguidas = tarjeta retirada o danada: se cierra todo
               y se vuelve a montar (al reinsertarla se abre un archivo nuevo). */
            if (++err_run >= LOG_ERR_RESET)
            {
                (void)f_close(&s_file);
                (void)f_mount(NULL, USERPath, 0);
                open = 0u; mounted = 0u; err_run = 0u;
                sd_logging_ok = 0u;
                continue;
            }
        }
        else
        {
            err_run = 0u;
        }

        /* f_sync ~1 vez por segundo: si se corta la alimentacion se pierde
           como maximo el ultimo segundo, sin reescribir la FAT cada 100 ms. */
        if (++sync_div >= LOG_SYNC_BLOCKS)
        {
            (void)f_sync(&s_file);
            sync_div = 0u;
        }
    }
}

/* ---------------------------------------------------------------------------
 * Funciones publicas
 * ------------------------------------------------------------------------- */
void ECG_Logger_CreateQueue(void)
{
    s_stream = xStreamBufferCreate(ECG_BLOCK_LEN * sizeof(int16_t) * LOG_QUEUE_BLOCKS,
                                   ECG_BLOCK_LEN * sizeof(int16_t));
    configASSERT(s_stream != NULL);
}

void ECG_Logger_Start(void)
{
    configASSERT(xTaskCreate(ECG_Logger_Task, "LOG", ECG_LOG_TASK_STACK, NULL,
                             ECG_LOG_TASK_PRIO, NULL) == pdPASS);
}

void ECG_Logger_Push(const int16_t *block)
{
    const size_t bytes = ECG_BLOCK_LEN * sizeof(int16_t);
    if ((s_stream != NULL) && (xStreamBufferSpacesAvailable(s_stream) >= bytes))
    {
        (void)xStreamBufferSend(s_stream, block, bytes, 0u);
    }
}
