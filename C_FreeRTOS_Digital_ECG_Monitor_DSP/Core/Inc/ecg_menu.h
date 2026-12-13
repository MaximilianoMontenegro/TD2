/**
 ******************************************************************************
 * @file    ecg_menu.h
 * @brief   Menu de usuario: maquina de estados manejada con el teclado 1x4
 *          (etapa PROCESAR de la interfaz).
 *
 * @details Las teclas cambian de funcion segun la pantalla ("teclas de
 *          funcion variable"); la barra inferior de la pantalla muestra que
 *          hace cada una en cada momento.
 *
 *          MONITOR (como pide el anteproyecto):
 *          | 1: APAGAR/ENCENDER | 2: PAUSA | 3: PLAY | 4: MENU |
 *          - APAGAR pone el AD8232 en reposo (SDN) y cierra el archivo de la
 *            SD (la tarjeta se puede retirar). ENCENDER abre un archivo nuevo.
 *          - PAUSA congela el trazo (la medicion y el registro siguen).
 *
 *          MENU y submenus:   | 1: ATRAS | 2: SUBIR | 3: BAJAR | 4: OK |
 *          @verbatim
 *          MENU -> GANANCIA      AUTO / X0.5 / X1 / X2 / X4
 *               -> FILTRO        FIR FASE LINEAL / NOTCH + IIR (cambio en vivo)
 *               -> GRABACION SD  grabar si/no, marcar evento, archivo y tiempo
 *               -> ALARMAS FC    activar, FC minima y maxima
 *               -> DIAGNOSTICO   CPU, calidad de senal, SD, memoria
 *               -> VOLVER
 *          @endverbatim
 *
 *          El modulo no dibuja: arma una "vista" (titulo, renglones y
 *          etiquetas de las teclas) que ecg_display.c muestra. Lo llama
 *          la tarea de pantalla, que es la duena del display.
 *
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#ifndef ECG_MENU_H
#define ECG_MENU_H

#include <stdint.h>

#define MENU_COLS        20u    /**< Caracteres por renglon (tamano 2).       */
#define MENU_LINES        7u    /**< Renglones bajo el titulo.                */

/** Que ocupa la zona del grafico. */
typedef enum
{
    MENU_SCR_MONITOR = 0,       /**< Trazo de ECG (medicion o pausa).          */
    MENU_SCR_LIST               /**< Titulo + renglones (menu, detenido, info). */
} menu_scr_t;

/** Lo que la pantalla tiene que mostrar. */
typedef struct
{
    menu_scr_t  scr;
    char        title[MENU_COLS + 1u];
    char        line[MENU_LINES][MENU_COLS + 1u];
    uint8_t     n_lines;
    int8_t      sel;              /**< Renglon seleccionado, -1 = ninguno.     */
    const char *keys[4];          /**< Etiquetas de las teclas 1 a 4.          */
    uint8_t     keys_hl;          /**< Bit k = 1: tecla k+1 resaltada.         */
    uint32_t    version;          /**< Cambia cada vez que hay que redibujar.  */
} menu_view_t;

/**
 * @brief  Procesa un evento del teclado (ver ecg_keys.h).
 * @param  ev  Tipo | tecla.
 */
void ECG_Menu_HandleKey(uint8_t ev);

/** @brief Llamar 1 vez por segundo: refresca las pantallas con datos en vivo. */
void ECG_Menu_Tick1s(void);

/** @brief Vista actual para la pantalla. */
const menu_view_t *ECG_Menu_View(void);

/* ---- Configuracion elegida por el usuario (la leen las otras tareas) ---- */
uint8_t  ECG_Menu_Measuring(void);   /**< 1 = midiendo, 0 = apagado.               */
uint8_t  ECG_Menu_Paused(void);      /**< 1 = trazo congelado.                     */
uint8_t  ECG_Menu_GainFixed(void);   /**< Indice de ganancia fija; 0xFF = auto.    */
uint8_t  ECG_Menu_FilterIir(void);   /**< 1 = notch + IIR, 0 = FIR.                */
uint8_t  ECG_Menu_Recording(void);   /**< 1 = grabar en la SD.                     */
uint32_t ECG_Menu_MarkCount(void);   /**< Eventos marcados (contador creciente).   */

/**
 * @brief  Estado de la alarma de FC con la ultima medicion valida.
 * @return 0 = sin alarma, 1 = FC baja, 2 = FC alta.
 */
uint8_t  ECG_Menu_Alarm(void);

#endif /* ECG_MENU_H */
