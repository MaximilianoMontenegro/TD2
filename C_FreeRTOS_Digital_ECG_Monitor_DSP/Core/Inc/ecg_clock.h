/**
 ******************************************************************************
 * @file    ecg_clock.h
 * @brief   Reloj del sistema con respaldo automatico HSE -> HSI.
 *
 * @details El USB full speed necesita 48 MHz con +-0,25 % de error, y el
 *          oscilador interno HSI tiene +-1 %. Por eso, cuando hay USB,
 *          CubeMX exige el reloj externo HSE: en la Nucleo son los 8 MHz que
 *          entrega el ST-LINK por su salida MCO (pin PH0, modo "bypass").
 *          @verbatim
 *          HSE 8 MHz /8 = 1 MHz  x336 = 336 MHz  /4 = 84 MHz  (SYSCLK)
 *                                               /7 = 48 MHz  (USB)
 *          @endverbatim
 *          Si esa senal no llega (puente SB50 abierto, placa clon...), la
 *          configuracion generada por CubeMX falla y el micro queda colgado
 *          en Error_Handler(). Este modulo lo evita: si el error ocurre
 *          mientras se configura el reloj, arma el mismo arbol con el HSI
 *          (16 MHz /16 = 1 MHz, el resto igual) y deja seguir el arranque.
 *          Todo funciona igual; el USB queda fuera de tolerancia y puede
 *          fallar segun la PC. El menu DIAGNOSTICO muestra que reloj se usa.
 *
 *          Uso en main.c (bloques USER CODE):
 *          @code
 *          USER CODE Init:               ECG_Clock_BeginConfig();
 *          USER CODE SysInit:            ECG_Clock_EndConfig();
 *          USER CODE Error_Handler_Debug: if (ECG_Clock_HandleError() != 0u) { return; }
 *          @endcode
 *
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#ifndef ECG_CLOCK_H
#define ECG_CLOCK_H

#include <stdint.h>

/** @brief Marca el inicio de SystemClock_Config(). */
void ECG_Clock_BeginConfig(void);

/** @brief Marca el fin de SystemClock_Config() y registra la fuente usada. */
void ECG_Clock_EndConfig(void);

/**
 * @brief  Llamar desde Error_Handler().
 * @return 1 si el error era del reloj y ya se paso al HSI (Error_Handler
 *         debe retornar); 0 si es otro error (Error_Handler sigue como siempre).
 */
uint8_t ECG_Clock_HandleError(void);

/** 1 = el sistema corre con el HSE del ST-LINK (USB dentro de norma);
    0 = corre con el HSI interno (respaldo). */
extern volatile uint8_t clk_hse_ok;

#endif /* ECG_CLOCK_H */
