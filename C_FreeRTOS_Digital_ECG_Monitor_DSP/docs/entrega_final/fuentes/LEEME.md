# Fuentes de la documentación

Los documentos se generan desde texto con marcas simples (`src/*.md`) con `build.py`
(python-docx). Las figuras están en `figs/` y `v2media/`; los scripts `fig_*.py` las regeneran.

Regenerar un documento (desde esta carpeta):

    python build.py src/usuario.md salida/Manual_Usuario.docx src/meta_usuario.json
    powershell -NoProfile -ExecutionPolicy Bypass -File .\word_pdf.ps1 salida\Manual_Usuario.docx

El informe se arma uniendo `inf_a.md + inf_b.md + inf_c.md` en `informe.md`.
`word_pdf.ps1` abre Word, actualiza índice y referencias y exporta el PDF.
Los bloques `!src` toman el código directamente del proyecto (`proyecto_dir` en el meta),
por lo que si se cambia el firmware hay que revisar los rangos de líneas `Lnn-Lmm`.
