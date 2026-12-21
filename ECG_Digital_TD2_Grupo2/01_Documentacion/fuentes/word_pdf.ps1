param([string]$docx)
$docx = (Resolve-Path $docx).Path
$pdf = [System.IO.Path]::ChangeExtension($docx, ".pdf")
$app = New-Object -ComObject Word.Application
$propia = ($app.Documents.Count -eq 0)
$app.Visible = $false
$app.DisplayAlerts = 0
$d = $app.Documents.Open($docx, $false, $false, $false)
try {
  foreach ($t in $d.TablesOfContents) { $t.Update() }
  $d.Fields.Update() | Out-Null
  foreach ($t in $d.TablesOfContents) { $t.Update() }
  $d.Save()
  $d.ExportAsFixedFormat($pdf, 17)
  "paginas: " + $d.ComputeStatistics(2)
} finally {
  $d.Close($false)
  if ($propia -and $app.Documents.Count -eq 0) { $app.Quit() } else { "instancia compartida: no se cierra Word" }
  [System.Runtime.InteropServices.Marshal]::ReleaseComObject($app) | Out-Null
}
"pdf: $pdf"
