/**
 ******************************************************************************
 * @file    ecg_keys.c
 * @brief   Lectura del teclado 1x4 con antirrebote y repeticion.
 * @details Ver ecg_keys.h para el conexionado.
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#include "ecg_keys.h"
#include "ecg_config.h"
#include "main.h"
#include "FreeRTOS.h"
#include "queue.h"
#include "task.h"

/* ---------------------------------------------------------------------------
 * Pines. Si en CubeMX se etiquetan como KEY_1..KEY_4 se usan esos nombres;
 * si no, estos valores por defecto. En ambos casos la configuracion
 * (entrada con pull-up) la hace ECG_Keys_Start().
 * ------------------------------------------------------------------------- */
/* Ficha de 5 pines enchufada en CN10, fila de pines pares 20-22-24-26-28.
   Las pistas del teclado no siguen el orden de los numeros impresos: el
   orden real (verificado en la placa) es 3-4-1-2 a partir del comun. */
#ifndef KEY_1_Pin
#define KEY_1_Pin        GPIO_PIN_15    /* PB15, CN10 pin 26 */
#define KEY_1_GPIO_Port  GPIOB
#endif
#ifndef KEY_2_Pin
#define KEY_2_Pin        GPIO_PIN_14    /* PB14, CN10 pin 28 */
#define KEY_2_GPIO_Port  GPIOB
#endif
#ifndef KEY_3_Pin
#define KEY_3_Pin        GPIO_PIN_2     /* PB2,  CN10 pin 22 (al lado de GND) */
#define KEY_3_GPIO_Port  GPIOB
#endif
#ifndef KEY_4_Pin
#define KEY_4_Pin        GPIO_PIN_1     /* PB1,  CN10 pin 24 */
#define KEY_4_GPIO_Port  GPIOB
#endif

#define KEYS_N              4u
#define KEYS_PERIOD_MS     10u     /**< Periodo de lectura.                        */
#define KEYS_DEBOUNCE       3u     /**< Lecturas iguales para aceptar (30 ms).     */
#define KEYS_REPEAT_DELAY  60u     /**< Inicio de la repeticion: 60 x 10 = 600 ms. */
#define KEYS_REPEAT_EVERY  15u     /**< Periodo de repeticion: 150 ms.             */
#define KEYS_QUEUE_LEN      8u

/* ---------------------------------------------------------------------------
 * Variables
 * ------------------------------------------------------------------------- */
volatile uint8_t keys_state = 0u;

static GPIO_TypeDef *const s_port[KEYS_N] = { KEY_1_GPIO_Port, KEY_2_GPIO_Port,
                                              KEY_3_GPIO_Port, KEY_4_GPIO_Port };
static const uint16_t      s_pin[KEYS_N]  = { KEY_1_Pin, KEY_2_Pin, KEY_3_Pin, KEY_4_Pin };
static QueueHandle_t       s_queue = NULL;

/* ---------------------------------------------------------------------------
 * Funciones privadas
 * ------------------------------------------------------------------------- */

/** @brief Lee las 4 teclas: bit k = 1 si la tecla k+1 esta apretada (pin en 0). */
static uint8_t ECG_Keys_ReadRaw(void)
{
    uint8_t m = 0u;
    for (uint8_t k = 0u; k < KEYS_N; k++)
    {
        if ((s_port[k]->IDR & s_pin[k]) == 0u) { m |= (uint8_t)(1u << k); }
    }
    return m;
}

/**
 * @brief  Tarea de lectura (no retorna). Corre cada 10 ms exactos
 *         (vTaskDelayUntil) y publica eventos en la cola.
 * @param  argument  No usado.
 */
static void ECG_Keys_Task(void *argument)
{
    uint8_t  stable = 0u;              /* estado aceptado (sin rebotes) */
    uint8_t  count[KEYS_N] = { 0u };   /* lecturas distintas seguidas    */
    uint16_t held[KEYS_N]  = { 0u };   /* tiempo apretada, en periodos   */
    TickType_t t = xTaskGetTickCount();
    (void)argument;

    for (;;)
    {
        vTaskDelayUntil(&t, pdMS_TO_TICKS(KEYS_PERIOD_MS));
        uint8_t raw = ECG_Keys_ReadRaw();

        for (uint8_t k = 0u; k < KEYS_N; k++)
        {
            uint8_t bit = (uint8_t)(1u << k);
            uint8_t ev  = 0u;

            /* Antirrebote: el cambio se acepta tras KEYS_DEBOUNCE lecturas. */
            if ((raw & bit) != (stable & bit))
            {
                if (++count[k] >= KEYS_DEBOUNCE)
                {
                    count[k] = 0u;
                    stable ^= bit;
                    held[k] = 0u;
                    if ((stable & bit) != 0u) { ev = (uint8_t)(KEY_EV_PRESS | (k + 1u)); }
                }
            }
            else
            {
                count[k] = 0u;
                /* Repeticion mientras se mantiene apretada. */
                if ((stable & bit) != 0u)
                {
                    held[k]++;
                    if ((held[k] >= KEYS_REPEAT_DELAY) &&
                        (((held[k] - KEYS_REPEAT_DELAY) % KEYS_REPEAT_EVERY) == 0u))
                    {
                        ev = (uint8_t)(KEY_EV_REPEAT | (k + 1u));
                    }
                }
            }
            if (ev != 0u) { (void)xQueueSend(s_queue, &ev, 0u); }   /* cola llena: se pierde */
        }
        keys_state = stable;
    }
}

/* ---------------------------------------------------------------------------
 * Funciones publicas
 * ------------------------------------------------------------------------- */
void ECG_Keys_Start(void)
{
    GPIO_InitTypeDef g = { 0 };
    g.Mode  = GPIO_MODE_INPUT;
    g.Pull  = GPIO_PULLUP;
    g.Speed = GPIO_SPEED_FREQ_LOW;
    for (uint8_t k = 0u; k < KEYS_N; k++)
    {
        g.Pin = s_pin[k];
        HAL_GPIO_Init(s_port[k], &g);
    }

    s_queue = xQueueCreate(KEYS_QUEUE_LEN, sizeof(uint8_t));
    configASSERT(s_queue != NULL);
    configASSERT(xTaskCreate(ECG_Keys_Task, "KEYS", ECG_KEYS_TASK_STACK, NULL,
                             ECG_KEYS_TASK_PRIO, NULL) == pdPASS);
}

uint8_t ECG_Keys_Get(uint8_t *ev)
{
    return (s_queue != NULL) && (xQueueReceive(s_queue, ev, 0u) == pdTRUE) ? 1u : 0u;
}
