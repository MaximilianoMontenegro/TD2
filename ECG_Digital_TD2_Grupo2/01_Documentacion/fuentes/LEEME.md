# Fuentes de la documentación

Los documentos se escriben en texto (`src/*.md`) y se convierten a Word con `build.py`; Word los exporta a PDF.

| Archivo o carpeta | Contenido |
|---|---|
| `src/` | Textos: informe (`inf_a.md`, `inf_b.md`, `inf_c.md`), anexo, manuales y sus datos de carátula (`meta_*.json`). |
| `figs/` | Figuras usadas por los documentos. |
| `v2media/` | Figuras heredadas del informe de avance. |
| `fotos_video/` | Cuadros de los videos usados para las fotos de pantalla. |
| `fotos_hw/` | Fotos del shield, del prototipo cableado y del gabinete ya procesadas (fondo blanco, perspectiva corregida). |
| `procesamiento_fotos/` | Funciones usadas para enderezar las fotos y quitar el fondo, y el dibujo del shield a partir del archivo de KiCad. |
| `fig_*.py`, `dib.py` | Generan los diagramas y las composiciones de fotos de `figs/`. |
| `build.py`, `word_pdf.ps1` | Conversión a Word y exportación a PDF. |

## Regenerar

Requiere Python 3.10 o posterior con `python-docx`, `matplotlib`, `numpy`, `opencv-python` y `Pillow`, y Microsoft Word para el PDF.

```
python fig_bloques.py
python fig_diag.py
python fig_diag2.py
python fig_manual.py
python fig_fotos3.py
```

El informe se arma uniendo sus tres partes (en PowerShell):

```
Get-Content src/inf_a.md, src/inf_b.md, src/inf_c.md -Encoding UTF8 | Set-Content src/informe.md -Encoding UTF8
python build.py src/informe.md out/Informe_final.docx src/meta_informe.json
powershell -ExecutionPolicy Bypass -File ./word_pdf.ps1 out/Informe_final.docx
```

Lo mismo para `anexo`, `ingenieria`, `reparaciones`, `usuario` y `resumen` (cada uno con su `meta_*.json`). El resumen (`src/resumen.md`) tiene la carátula, 5 páginas del informe y 2 de cada manual: si se agrega texto, verificar que cada parte siga en su cantidad de páginas.
