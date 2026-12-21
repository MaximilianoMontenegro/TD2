/**
 ******************************************************************************
 * @file    ecg_keys.h
 * @brief   Teclado de membrana 1x4: lectura con antirrebote (etapa ESCRUTAR).
 *
 * @details Conexionado: la ficha de 5 pines del teclado se enchufa directo en
 *          5 pines seguidos de la fila de pines pares del conector morpho
 *          CN10 de la Nucleo (libre del shield), con el comun sobre GND:
 *          | Teclado | Pin MCU | CN10 |
 *          |---------|---------|------|
 *          | comun   | GND     | 20   |
 *          | tecla 3 | PB2     | 22   |
 *          | tecla 4 | PB1     | 24   |
 *          | tecla 1 | PB15    | 26   |
 *          | tecla 2 | PB14    | 28   |
 *          (las pistas del teclado vienen en orden 3-4-1-2 desde el comun)
 *          (PB2 tambien es BOOT1, pero solo se lee al arrancar si BOOT0 = 1;
 *          en la Nucleo BOOT0 esta a GND, asi que se usa como GPIO normal.)
 *
 *          Entradas con pull-up interno: sin apretar se lee 1, apretando 0
 *          (la tecla une el pin con el comun = GND). No hacen falta
 *          componentes externos.
 *
 *          Una tarea lee las 4 teclas cada 10 ms. Una tecla cambia de estado
 *          solo si se lee igual 3 veces seguidas (30 ms): asi se filtran los
 *          rebotes mecanicos del contacto. Cada pulsacion genera un evento en
 *          una cola de FreeRTOS; si se mantiene apretada mas de 0,6 s genera
 *          eventos de repeticion cada 0,15 s (para subir/bajar valores rapido).
 *
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#ifndef ECG_KEYS_H
#define ECG_KEYS_H

#include <stdint.h>

/** Tipo de evento (nibble alto); el nibble bajo es la tecla, 1 a 4. */
#define KEY_EV_PRESS    0x10u   /**< La tecla se acaba de apretar.              */
#define KEY_EV_REPEAT   0x20u   /**< La tecla sigue apretada (repeticion).      */

/** Arma un evento: tipo | numero de tecla. */
#define KEY_EV_TYPE(ev) ((uint8_t)((ev) & 0xF0u))
#define KEY_EV_KEY(ev)  ((uint8_t)((ev) & 0x0Fu))

/**
 * @brief  Configura los pines, crea la cola de eventos y la tarea de lectura.
 * @note   Llamar antes de osKernelStart().
 */
void ECG_Keys_Start(void);

/**
 * @brief  Saca un evento de la cola sin esperar.
 * @param  ev  Salida: evento (tipo | tecla).
 * @return 1 si habia un evento, 0 si la cola estaba vacia.
 */
uint8_t ECG_Keys_Get(uint8_t *ev);

/** Teclas apretadas en este momento (bit 0 = tecla 1), para depuracion. */
extern volatile uint8_t keys_state;

#endif /* ECG_KEYS_H */
