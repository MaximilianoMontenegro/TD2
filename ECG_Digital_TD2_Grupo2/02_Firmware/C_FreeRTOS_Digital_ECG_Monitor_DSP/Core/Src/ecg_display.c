/**
 ******************************************************************************
 * @file    ecg_display.c
 * @brief   Tarea de pantalla: barra de teclas, panel de parametros y zona
 *          grafica (latido o menu).
 *
 * @details Distribucion en coordenadas del codigo (el panel tiene el eje Y
 *          espejado: y = 0 queda abajo en la pantalla fisica):
 *          @verbatim
 *          y =   0..11   barra de teclas: que hace cada tecla 1..4 (abajo de todo)
 *          y =  13..33   encabezado: ECG, ganancia, filtro, USB, REC, estado
 *          y =  34..168  panel: FC, RR, QRS, R, VAR con referencia y estado
 *          y = 172..319  grafico de un latido, o el menu (arriba de todo)
 *          @endverbatim
 *          Escala del grafico (papel de ECG ampliado): 1 px = 1 muestra = 4 ms
 *          en horizontal; en vertical, ganancia X1 = 100 px por mV.
 *          El panel solo redibuja lo que cambio (cache): cada caracter cuesta
 *          varios ms en el bus paralelo.
 *
 * @author  Grupo TD II - UTN FRBA
 ******************************************************************************
 */
#include "ecg_display.h"
#include "ecg_dsp.h"
#include "ecg_qrs.h"
#include "ecg_menu.h"
#include "ecg_keys.h"
#include "ecg_logger.h"
#include "ecg_usb.h"
#include "ili9341.h"
#include "FreeRTOS.h"
#include "stream_buffer.h"
#include "task.h"
#include <string.h>

/* ---------------------------------------------------------------------------
 * Configuracion
 * ------------------------------------------------------------------------- */
#define DISPLAY_ROTATION    0      /**< 0 o 2: si se ve cabeza abajo, cambiar.     */
#define SK_H               12      /**< Barra de teclas: filas 0..11.              */
#define PANEL_Y0           13      /**< Desplazamiento del encabezado y el panel.  */
#define PY(y)   ((uint16_t)((y) + PANEL_Y0))
#define PANEL_H           169      /**< Panel: filas 13..168.                      */
#define GRAPH_Y           172      /**< Grafico: filas 172..319 (= ECG_GRID_TOP).  */
#define GRAPH_H           148      /**< Alto del grafico en pixeles.               */
#define GRAPH_W           240      /**< Ancho del grafico = muestras dibujadas.    */
#define ECG_INVERT          1      /**< 1 si la R apunta hacia abajo (polaridad).  */

#define ECG_RING_LEN      512u     /**< Anillo de 2 s de senal (potencia de 2).    */
#define BEAT_PRE           96u     /**< Muestras antes de la R (384 ms: onda P).   */
#define BEAT_POST   ((uint32_t)GRAPH_W - BEAT_PRE)  /**< 576 ms despues: onda T.   */
#define ECG_REFRESH       250u     /**< Refresco del trazo y el panel: 1 s.        */
#define ECG_FREE_RUN      750u     /**< Sin latido valido en 3 s: senal libre.     */
#define STREAM_MSGS         8u     /**< Capacidad del StreamBuffer en mensajes.    */
#define WAIT_MS            40u     /**< Espera maxima de un bloque: las teclas se
                                        atienden al menos cada 40 ms.             */

#define ECG_PX_PER_MV   100.0f     /**< Ganancia X1: 10 px = 0,1 mV (10 mm/mV).    */
#define ECG_GRID_BOLD   0xC800u    /**< Rojo claro (RGB565): cuadro grande.        */
#define SK_BG           0x2104u    /**< Gris oscuro: fondo de la barra de teclas.  */
#define LIST_ROW           18      /**< Alto de un renglon del menu.               */

/* ---------------------------------------------------------------------------
 * Variables
 * ------------------------------------------------------------------------- */
volatile uint32_t disp_gap_count = 0u;
static StreamBufferHandle_t s_stream = NULL;          /**< DSP -> pantalla. */

static const float gains[] = { 0.5f, 1.0f, 1.5f, 2.0f, 3.0f, 4.0f, 6.0f, 8.0f };
static int16_t s_win[GRAPH_W];       /**< Ultima ventana dibujada (para redibujar en pausa). */
static uint8_t s_win_ok = 0u;        /**< 1 = s_win tiene datos.                              */
static uint8_t s_list_valid = 0u;    /**< 1 = la lista dibujada sigue en pantalla.            */

/* ---------------------------------------------------------------------------
 * Funciones privadas: panel
 * ------------------------------------------------------------------------- */

/**
 * @brief  Dibuja el estado de un parametro frente a su rango normal [lo, hi].
 * @param  y      Fila de la pantalla.
 * @param  shown  Cache: estado que ya esta dibujado (se actualiza).
 * @param  valid  0 = sin dato confiable ("---").
 * @param  v      Valor medido.
 * @param  lo     Limite inferior normal.
 * @param  hi     Limite superior normal.
 */
static void ECG_Display_DrawStatus(uint16_t y, int8_t *shown, uint8_t valid,
                                   float v, float lo, float hi)
{
    static const char *const txt[] = { "---    ", "BAJO   ", "ALTO   ", "NORMAL " };
    int8_t st = (valid == 0u) ? 0 : ((v < lo) ? 1 : ((v > hi) ? 2 : 3));

    if (st == *shown) { return; }
    *shown = st;
    ILI9341_WriteString(150, y, txt[st],
                        (st == 3) ? ILI9341_GREEN : ((st == 0) ? ILI9341_WHITE : ILI9341_YELLOW),
                        ILI9341_BLUE, 2);
}

/**
 * @brief  Escribe un valor numerico en el panel, o "---" si no es valido.
 * @param  x, y     Posicion.
 * @param  v        Valor; negativo = no valido.
 * @param  scale    El valor mostrado es v / scale (1 o 100).
 * @param  dec      Decimales.
 * @param  unit     Unidad ("MS", "MV", "%", "").
 * @param  width    Ancho fijo del campo en caracteres.
 * @param  size     Tamano de letra (2 o 3).
 */
static void ECG_Display_Value(uint16_t x, uint16_t y, int32_t v, float scale,
                              uint8_t dec, const char *unit, uint8_t width, uint8_t size)
{
    if (v < 0)
    {
        ILI9341_WriteString(x, y, (width <= 3u) ? "---" : "---    ",
                            ILI9341_WHITE, ILI9341_BLUE, size);
    }
    else
    {
        ILI9341_UpdateValueFixed(x, y, (float)v / scale, dec, unit, width,
                                 ILI9341_WHITE, ILI9341_BLUE, size);
    }
}

/**
 * @brief  Actualiza el encabezado y el panel de datos (solo lo que cambio).
 * @param  gidx  Indice de la ganancia actual del grafico.
 * @param  tick  Contador de segundos (para el parpadeo de la alarma).
 * @details Sin senal limpia (SQI de ecg_qrs.c) no se muestra ningun valor.
 *          Estado (prioridad de mayor a menor): APAGADO, LEAD OFF, alarma de
 *          FC (parpadea), OK, RUIDO.
 */
static void ECG_Display_UpdatePanel(uint8_t gidx, uint32_t tick)
{
    static const char *const gain_txt[] = { "X0.5", "X1  ", "X1.5", "X2  ",
                                            "X3  ", "X4  ", "X6  ", "X8  " };
    static const char *const st_txt[] = { " APAGADO", "LEAD OFF", "   RUIDO", "      OK",
                                          " FC BAJA", " FC ALTA", "        " };
    static const uint16_t st_col[] = { ILI9341_GRAY, ILI9341_RED, ILI9341_YELLOW, ILI9341_GREEN,
                                       ILI9341_RED, ILI9341_RED, ILI9341_RED };
    static int32_t c_gain = -1, c_lead = -1, c_bpm = -2, c_rr = -2, c_filt = -1, c_rec = -1, c_usb = -1;
    static int32_t c_qrs = -2, c_rmv = -2, c_var = -2, c_rit = -1;
    static int8_t  c_st[4] = { -1, -1, -1, -1 };

    uint8_t meas  = ECG_Menu_Measuring();
    uint8_t lead  = ecg_lead_status;
    uint8_t ok    = ((ecg_sqi_ok != 0u) && (lead == 0u) && (meas != 0u)) ? 1u : 0u;
    uint8_t alarm = ECG_Menu_Alarm();
    int32_t v;

    /* ---- encabezado ---- */
    if ((int32_t)gidx != c_gain)
    {
        c_gain = gidx;
        ILI9341_WriteString(48, PY(3), gain_txt[gidx], ILI9341_WHITE, ILI9341_BLUE, 2);
    }
    v = ECG_Menu_FilterIir();
    if (v != c_filt)
    {
        c_filt = v;
        ILI9341_WriteString(100, PY(2), (v != 0) ? "IIR" : "FIR", ILI9341_CYAN, ILI9341_BLUE, 1);
    }
    v = sd_logging_ok;
    if (v != c_rec)
    {
        c_rec = v;
        ILI9341_WriteString(100, PY(11), (v != 0) ? "REC" : "   ", ILI9341_RED, ILI9341_BLUE, 1);
    }
    v = ECG_USB_Connected();                 /* PC conectada por USB */
    if (v != c_usb)
    {
        c_usb = v;
        ILI9341_WriteString(122, PY(2), (v != 0) ? "USB" : "   ", ILI9341_GREEN, ILI9341_BLUE, 1);
    }

    if (meas == 0u)          { v = 0; }
    else if (lead != 0u)     { v = 1; }
    else if (alarm != 0u)    { v = ((tick & 1u) != 0u) ? 6 : (int32_t)(3u + alarm); }  /* parpadea */
    else if (ok != 0u)       { v = 3; }
    else                     { v = 2; }
    if (v != c_lead)
    {
        c_lead = v;
        ILI9341_WriteString(144, PY(3), st_txt[v], st_col[v], ILI9341_BLUE, 2);
    }

    /* ---- valores en vivo (-1 = "---") ---- */
    v = ok ? (int32_t)ecg_bpm : -1;
    if (v != c_bpm) { c_bpm = v; ECG_Display_Value(46, PY(26), v, 1.0f, 0u, "", 3u, 3u); }

    v = ok ? (int32_t)ecg_rr_ms : -1;
    if (v != c_rr)  { c_rr = v;  ECG_Display_Value(46, PY(62), v, 1.0f, 0u, "MS", 7u, 2u); }

    v = (ok && (ecg_qrs_ms > 0u)) ? (int32_t)ecg_qrs_ms : -1;
    if (v != c_qrs) { c_qrs = v; ECG_Display_Value(46, PY(87), v, 1.0f, 0u, "MS", 7u, 2u); }

    v = ok ? (int32_t)((ecg_r_mv * 100.0f) + 0.5f) : -1;
    if (v != c_rmv) { c_rmv = v; ECG_Display_Value(46, PY(112), v, 100.0f, 2u, "MV", 7u, 2u); }

    v = ok ? (int32_t)ecg_rr_var_pct : -1;
    if (v != c_var) { c_var = v; ECG_Display_Value(46, PY(137), v, 1.0f, 0u, "%", 7u, 2u); }

    /* ---- estado frente a la referencia normal del adulto en reposo ---- */
    ECG_Display_DrawStatus(PY(36),  &c_st[0], ok, (float)ecg_bpm,   60.0f,  100.0f);
    ECG_Display_DrawStatus(PY(66),  &c_st[1], ok, (float)ecg_rr_ms, 600.0f, 1000.0f);
    ECG_Display_DrawStatus(PY(91),  &c_st[2], (uint8_t)(ok && (ecg_qrs_ms > 0u)),
                           (float)ecg_qrs_ms, 0.0f, 119.0f);
    ECG_Display_DrawStatus(PY(116), &c_st[3], ok, ecg_r_mv, 0.5f, 2.0f);

    v = (ok == 0u) ? 0 : ((ecg_regular != 0u) ? 1 : 2);
    if (v != c_rit)
    {
        c_rit = v;
        if (v == 0)      { ILI9341_WriteString(150, PY(141), "---    ", ILI9341_WHITE,  ILI9341_BLUE, 2); }
        else if (v == 1) { ILI9341_WriteString(150, PY(141), "REGULAR", ILI9341_GREEN,  ILI9341_BLUE, 2); }
        else             { ILI9341_WriteString(150, PY(141), "IRREG. ", ILI9341_YELLOW, ILI9341_BLUE, 2); }
    }
}

/* ---------------------------------------------------------------------------
 * Funciones privadas: barra de teclas y menu
 * ------------------------------------------------------------------------- */

/**
 * @brief  Dibuja la barra con la funcion de cada tecla (4 casilleros de 60 px).
 * @param  v  Vista del menu (etiquetas y teclas resaltadas).
 */
static void ECG_Display_DrawSoftKeys(const menu_view_t *v)
{
    ILI9341_FillRectangle(0, 0, GRAPH_W, SK_H, SK_BG);
    for (uint8_t k = 0u; k < 4u; k++)
    {
        const char *t = v->keys[k];
        uint16_t len = (uint16_t)strlen(t);
        uint16_t x = (uint16_t)((k * 60u) + ((60u - (len * 6u)) / 2u));
        uint16_t col = ((v->keys_hl & (1u << k)) != 0u) ? ILI9341_YELLOW : ILI9341_WHITE;
        if (len != 0u) { ILI9341_WriteString(x, 2, t, col, SK_BG, 1); }
        if (k != 0u)   { ILI9341_DrawVLine((uint16_t)(k * 60u), 0, SK_H, ILI9341_GRAY); }
    }
}

/**
 * @brief  Dibuja una pantalla de lista (menu, submenu, detenido, diagnostico)
 *         en la zona del grafico.
 * @param  v  Vista con titulo, renglones y renglon seleccionado.
 * @details El panel esta espejado: el primer renglon (arriba en la pantalla
 *          fisica) es el de y mas alta. Solo se redibujan los renglones que
 *          cambiaron (las pantallas con datos en vivo se refrescan cada 1 s
 *          y borrar todo haria parpadear la imagen).
 */
static void ECG_Display_DrawList(const menu_view_t *v)
{
    static char s_title[MENU_COLS + 1u];
    static char s_rows[MENU_LINES][MENU_COLS + 1u];
    char row[MENU_COLS + 1u];
    const uint16_t y_title = (uint16_t)(GRAPH_Y + GRAPH_H - 4 - 14);   /* 302 */

    if ((s_list_valid == 0u) || (strcmp(v->title, s_title) != 0))
    {
        ILI9341_FillRectangle(0, GRAPH_Y, GRAPH_W, GRAPH_H, ILI9341_BLACK);
        ILI9341_WriteString(6, y_title, v->title, ILI9341_CYAN, ILI9341_BLACK, 2);
        ILI9341_DrawHLine(0, (uint16_t)(y_title - 3), GRAPH_W, ILI9341_CYAN);
        strcpy(s_title, v->title);
        memset(s_rows, 0, sizeof(s_rows));
        s_list_valid = 1u;
    }

    for (uint8_t i = 0u; i < MENU_LINES; i++)
    {
        uint8_t sel = (v->sel == (int8_t)i) ? 1u : 0u;
        size_t  len = 0u;
        memset(row, ' ', MENU_COLS);
        row[MENU_COLS] = '\0';
        if (i < v->n_lines)
        {
            row[0] = (sel != 0u) ? '>' : ' ';
            len = strlen(v->line[i]);
            if (len > (MENU_COLS - 1u)) { len = MENU_COLS - 1u; }
            memcpy(&row[1], v->line[i], len);
        }
        if (strcmp(row, s_rows[i]) != 0)
        {
            ILI9341_WriteString(0, (uint16_t)(y_title - (LIST_ROW * (i + 1u))), row,
                                (sel != 0u) ? ILI9341_YELLOW : ILI9341_WHITE, ILI9341_BLACK, 2);
            strcpy(s_rows[i], row);
        }
    }
}

/* ---------------------------------------------------------------------------
 * Funciones privadas: grafico
 * ------------------------------------------------------------------------- */

/**
 * @brief  Dibuja s_win (GRAPH_W muestras) centrado y con ganancia.
 * @param  gidx   Ganancia actual (entrada/salida).
 * @param  adapt  1 = recalcular la ganancia automatica (latido valido);
 *                0 = congelada (senal libre, ruido, pausa o ganancia fija).
 * @details Centro vertical = (max + min) / 2 de la ventana. La ganancia
 *          automatica sale del mayor pico a pico de los ultimos 4 latidos:
 *          sube a la mayor que deje el trazo en <= 80 % de la altura y baja
 *          solo si se pasa del 95 %.
 */
static void ECG_Display_Render(uint8_t *gidx, uint8_t adapt)
{
    static float   p2p_hist[4];
    static uint8_t ph = 0u;
    const uint8_t  gmax  = (uint8_t)((sizeof(gains) / sizeof(gains[0])) - 1u);
    const uint8_t  fixed = ECG_Menu_GainFixed();

    int16_t vmin = s_win[0], vmax = s_win[0];
    for (uint16_t c = 1u; c < GRAPH_W; c++)
    {
        if (s_win[c] < vmin) { vmin = s_win[c]; }
        if (s_win[c] > vmax) { vmax = s_win[c]; }
    }

    if (fixed != 0xFFu)
    {
        *gidx = fixed;                                   /* ganancia fija del menu */
    }
    else if (adapt != 0u)
    {
        p2p_hist[ph++ & 3u] = (float)(vmax - vmin);
        float p2p = p2p_hist[0];
        for (uint8_t k = 1u; k < 4u; k++) { if (p2p_hist[k] > p2p) { p2p = p2p_hist[k]; } }
        float p2p_px = (p2p / ECG_COUNTS_PER_MV) * ECG_PX_PER_MV;

        uint8_t best = 0u;
        for (uint8_t g = 0u; g <= gmax; g++)
        {
            if ((p2p_px * gains[g]) <= (0.80f * (float)GRAPH_H)) { best = g; }
        }
        if ((best > *gidx) || ((p2p_px * gains[*gidx]) > (0.95f * (float)GRAPH_H))) { *gidx = best; }
    }

    const float kpx    = ECG_PX_PER_MV * gains[*gidx] / ECG_COUNTS_PER_MV;
    const float centro = 0.5f * ((float)vmax + (float)vmin);
    int16_t yPrev = 0;

    for (uint16_t c = 0u; c < GRAPH_W; c++)
    {
        float dy = ((float)s_win[c] - centro) * kpx;
#if ECG_INVERT
        dy = -dy;
#endif
        int32_t y = (GRAPH_Y + (GRAPH_H / 2)) - (int32_t)dy;
        if (y < GRAPH_Y)                 { y = GRAPH_Y; }
        if (y > (GRAPH_Y + GRAPH_H - 1)) { y = GRAPH_Y + GRAPH_H - 1; }
        if (c == 0u)                     { yPrev = (int16_t)y; }

        /* Grilla de papel: linea fina cada 10 px (40 ms), gruesa cada 50 px (200 ms). */
        uint8_t vgrid = ((c % 50u) == 0u) ? 2u : (((c % 10u) == 0u) ? 1u : 0u);

        ILI9341_DrawGraphColumn(c, yPrev, (int16_t)y, vgrid,
                                ILI9341_GREEN, ECG_GRID_BOLD, ILI9341_BLACK);
        yPrev = (int16_t)y;
    }
    if (ECG_Menu_Paused() != 0u)
    {
        ILI9341_WriteString(4, (uint16_t)(GRAPH_Y + GRAPH_H - 12), "PAUSA", ILI9341_YELLOW, ILI9341_BLACK, 1);
    }
}

/**
 * @brief  Copia GRAPH_W muestras del anillo desde el indice absoluto 'start'
 *         y las dibuja.
 */
static void ECG_Display_DrawWindow(const int16_t *ring, uint32_t start, uint8_t *gidx, uint8_t adapt)
{
    for (uint16_t c = 0u; c < GRAPH_W; c++)
    {
        s_win[c] = ring[(start + c) & (ECG_RING_LEN - 1u)];
    }
    s_win_ok = 1u;
    ECG_Display_Render(gidx, adapt);
}

/* ---------------------------------------------------------------------------
 * Funciones publicas
 * ------------------------------------------------------------------------- */
void ECG_Display_Init(void)
{
    ILI9341_Init();
    ILI9341_SetRotation(DISPLAY_ROTATION);
    ILI9341_FillScreen(ILI9341_BLACK);

    ILI9341_FillRectangle(0, PANEL_Y0, GRAPH_W, PANEL_H - PANEL_Y0, ILI9341_BLUE);
    ILI9341_DrawHLine(0, PY(20), GRAPH_W, ILI9341_WHITE);
    ILI9341_DrawVLine(146, PY(22), PANEL_H - PY(22), ILI9341_WHITE);

    ILI9341_WriteString(4, PY(3), "ECG", ILI9341_WHITE, ILI9341_BLUE, 2);

    /* Nombres de los parametros. */
    ILI9341_WriteString(4,   PY(30), "FC",  ILI9341_CYAN, ILI9341_BLUE, 2);
    ILI9341_WriteString(104, PY(40), "LPM", ILI9341_CYAN, ILI9341_BLUE, 1);
    ILI9341_WriteString(4,   PY(62), "RR",  ILI9341_CYAN, ILI9341_BLUE, 2);
    ILI9341_WriteString(4,   PY(87), "QRS", ILI9341_CYAN, ILI9341_BLUE, 2);
    ILI9341_WriteString(4,  PY(112), "R",   ILI9341_CYAN, ILI9341_BLUE, 2);
    ILI9341_WriteString(4,  PY(137), "VAR", ILI9341_CYAN, ILI9341_BLUE, 2);

    /* Referencias normales en adulto en reposo (derivacion I / II). */
    ILI9341_WriteString(150,  PY(24), "60<=FC<=100",   ILI9341_WHITE, ILI9341_BLUE, 1);
    ILI9341_WriteString(150,  PY(57), "600<=RR<=1000", ILI9341_WHITE, ILI9341_BLUE, 1);
    ILI9341_WriteString(150,  PY(82), "QRS < 120 MS",  ILI9341_WHITE, ILI9341_BLUE, 1);
    ILI9341_WriteString(150, PY(107), "0.5<=R<=2.0MV", ILI9341_WHITE, ILI9341_BLUE, 1);
    ILI9341_WriteString(150, PY(132), "VAR RR < 20%",  ILI9341_WHITE, ILI9341_BLUE, 1);

    HAL_Delay(20);
}

void ECG_Display_CreateQueue(void)
{
    s_stream = xStreamBufferCreate(sizeof(ecg_msg_t) * STREAM_MSGS, sizeof(ecg_msg_t));
    configASSERT(s_stream != NULL);
}

void ECG_Display_Push(const ecg_msg_t *msg)
{
    if ((s_stream != NULL) &&
        (xStreamBufferSpacesAvailable(s_stream) >= sizeof(ecg_msg_t)))
    {
        (void)xStreamBufferSend(s_stream, msg, sizeof(ecg_msg_t), 0u);
    }
}

void ECG_Display_Task(void *argument)
{
    static int16_t   ring[ECG_RING_LEN];
    static ecg_msg_t msg;
    uint32_t latest = 0u, last_draw = 0u, tick = 0u;
    uint32_t pend_r = 0u, ready_r = 0u, drawn_r = 0u, gap_end = 0u;
    uint32_t seen_seq = ecg_beat_seq, view_ver = 0u;
    uint8_t  pend = 0u, ready = 0u, gidx = 1u, force = 0u;
    menu_scr_t scr_prev = MENU_SCR_MONITOR;
    (void)argument;

    for (;;)
    {
        /* ---- 1. datos: un bloque cada 100 ms (espera maxima WAIT_MS) ---- */
        if (xStreamBufferReceive(s_stream, &msg, sizeof(msg), pdMS_TO_TICKS(WAIT_MS)) == sizeof(msg))
        {
            /* Bloques perdidos: el hueco se rellena con el ultimo valor. Si no,
               quedaria senal de hace 2 s en el anillo y se dibujaria basura. */
            if ((latest != 0u) && (msg.base != latest))
            {
                uint32_t gap  = msg.base - latest;
                int16_t  last = ring[(latest - 1u) & (ECG_RING_LEN - 1u)];
                if (gap > ECG_RING_LEN) { gap = ECG_RING_LEN; }
                for (uint32_t k = 0u; k < gap; k++)
                {
                    ring[(msg.base - gap + k) & (ECG_RING_LEN - 1u)] = last;
                }
                gap_end = msg.base;
                disp_gap_count++;
            }
            for (uint16_t i = 0u; i < ECG_BLOCK_LEN; i++)
            {
                ring[(msg.base + i) & (ECG_RING_LEN - 1u)] = msg.s[i];
            }
            latest = msg.base + ECG_BLOCK_LEN;

            /* Nuevo latido valido publicado por el detector. */
            uint32_t seq = ecg_beat_seq;
            if (seq != seen_seq)
            {
                seen_seq = seq;
                __DMB();                  /* leer la posicion despues del contador */
                pend_r = ecg_beat_r_abs;
                pend   = 1u;
            }
            /* El latido esta listo cuando llego toda su ventana (hasta la onda T). */
            if ((pend != 0u) && (latest >= (pend_r + BEAT_POST)))
            {
                ready_r = pend_r;
                ready   = 1u;
                pend    = 0u;
            }
        }

        /* ---- 2. teclado -> menu ---- */
        uint8_t ev;
        while (ECG_Keys_Get(&ev) != 0u) { ECG_Menu_HandleKey(ev); }

        /* ---- 3. la vista del menu cambio: barra de teclas y zona grafica ---- */
        const menu_view_t *v = ECG_Menu_View();
        if (v->version != view_ver)
        {
            view_ver = v->version;
            ECG_Display_DrawSoftKeys(v);
            if (v->scr == MENU_SCR_LIST)
            {
                ECG_Display_DrawList(v);
            }
            else if (scr_prev == MENU_SCR_LIST)
            {
                force = 1u;                               /* volver a mostrar el trazo */
                s_list_valid = 0u;
            }
            else if ((ECG_Menu_Paused() != 0u) && (s_win_ok != 0u))
            {
                ECG_Display_Render(&gidx, 0u);            /* recien pausado: marca PAUSA */
            }
            scr_prev = v->scr;
        }

        /* ---- 4. cada 1 s: trazo y panel ---- */
        if (((latest - last_draw) >= ECG_REFRESH) || (force != 0u))
        {
            uint8_t forced = force;
            force = 0u;
            if (forced == 0u) { last_draw = latest; tick++; ECG_Menu_Tick1s(); }

            if (v->scr == MENU_SCR_MONITOR)
            {
                if (ECG_Menu_Paused() != 0u)
                {
                    if ((forced != 0u) && (s_win_ok != 0u)) { ECG_Display_Render(&gidx, 0u); }
                }
                else if ((ready != 0u) && ((latest - ready_r) < ECG_FREE_RUN))
                {
                    /* Solo latidos enteros en el anillo y sin huecos dentro. */
                    if (((ready_r != drawn_r) || (forced != 0u)) && (ready_r >= BEAT_PRE) &&
                        ((ready_r - BEAT_PRE) >= gap_end) &&
                        ((latest - (ready_r - BEAT_PRE)) <= ECG_RING_LEN))
                    {
                        ECG_Display_DrawWindow(ring, ready_r - BEAT_PRE, &gidx, 1u);
                        drawn_r = ready_r;
                    }
                }
                else if (latest >= GRAPH_W)
                {
                    ECG_Display_DrawWindow(ring, latest - GRAPH_W, &gidx, 0u);
                }
            }
            ECG_Display_UpdatePanel(gidx, tick);
        }
    }
}
