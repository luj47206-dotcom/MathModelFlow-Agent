param(
  [Parameter(Mandatory=$true)][string]$Deck,
  [Parameter(Mandatory=$true)][string]$OutputDirectory,
  [Parameter(Mandatory=$true)][string]$Stems
)
$app = $null
$presentation = $null
try {
  $names = $Stems.Split('|')
  $app = New-Object -ComObject PowerPoint.Application
  $presentation = $app.Presentations.Open((Resolve-Path -LiteralPath $Deck).Path, $true, $false, $false)
  if ($presentation.Slides.Count -ne $names.Count) {
    throw "PPTX slide count does not match diagram count."
  }
  for ($i = 1; $i -le $presentation.Slides.Count; $i++) {
    $target = Join-Path $OutputDirectory ($names[$i - 1] + '.png')
    $presentation.Slides.Item($i).Export($target, 'PNG', 2560, 1440)
  }
  Write-Output "PPT_PNG_EXPORT_PASS slides=$($presentation.Slides.Count)"
}
finally {
  if ($presentation) {
    $presentation.Close()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($presentation)
  }
  if ($app) {
    $app.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
  }
  [GC]::Collect()
  [GC]::WaitForPendingFinalizers()
}
