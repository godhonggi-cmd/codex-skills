param(
  [Parameter(Mandatory=$true)]
  [string]$BatchRoot,

  [string]$ManifestPath = "",
  [string]$SelectionPath = "",
  [switch]$Force
)

$ErrorActionPreference = "Stop"

function Resolve-FullPath([string]$PathValue) {
  return [System.IO.Path]::GetFullPath($PathValue)
}

function New-Directory([string]$PathValue) {
  if (-not [System.IO.Directory]::Exists($PathValue)) {
    New-Item -ItemType Directory -Force -Path $PathValue | Out-Null
  }
}

function New-ContactSheet {
  param(
    [Parameter(Mandatory=$true)][object[]]$Files,
    [Parameter(Mandatory=$true)][string]$Destination,
    [int]$Columns = 2
  )

  if ($Files.Count -eq 0) { return }

  Add-Type -AssemblyName System.Drawing
  $thumbW = 480
  $thumbH = 270
  $labelH = 32
  $rows = [math]::Ceiling($Files.Count / $Columns)
  $sheet = New-Object System.Drawing.Bitmap ($thumbW * $Columns), (($thumbH + $labelH) * $rows)
  $g = [System.Drawing.Graphics]::FromImage($sheet)
  $g.Clear([System.Drawing.Color]::FromArgb(28, 28, 28))
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $font = New-Object System.Drawing.Font("Arial", 16, [System.Drawing.FontStyle]::Bold)
  $brush = [System.Drawing.Brushes]::White

  for ($i = 0; $i -lt $Files.Count; $i++) {
    $file = $Files[$i]
    $col = $i % $Columns
    $row = [math]::Floor($i / $Columns)
    $x = $col * $thumbW
    $y = $row * ($thumbH + $labelH)
    $img = [System.Drawing.Image]::FromFile($file.FullName)
    $g.DrawImage($img, $x, $y + $labelH, $thumbW, $thumbH)
    $g.DrawString($file.BaseName, $font, $brush, $x + 10, $y + 6)
    $img.Dispose()
  }

  New-Directory ([System.IO.Path]::GetDirectoryName($Destination))
  $sheet.Save($Destination, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose()
  $sheet.Dispose()
  $font.Dispose()
}

$BatchRoot = Resolve-FullPath $BatchRoot
if ($ManifestPath -eq "") {
  $ManifestPath = Join-Path $BatchRoot "download_manifest.json"
}
if ($SelectionPath -eq "") {
  $SelectionPath = Join-Path $BatchRoot "selection_log.csv"
}

if (-not (Test-Path -LiteralPath $ManifestPath)) {
  throw "Missing download manifest: $ManifestPath"
}

$manifest = Get-Content -Raw -LiteralPath $ManifestPath | ConvertFrom-Json
foreach ($item in $manifest) {
  $dest = $item.dest
  if (-not [System.IO.Path]::IsPathRooted($dest)) {
    $dest = Join-Path $BatchRoot $dest
  }
  New-Directory ([System.IO.Path]::GetDirectoryName($dest))
  if ($Force -or -not (Test-Path -LiteralPath $dest)) {
    Invoke-WebRequest -Uri $item.url -OutFile $dest -UseBasicParsing
  }
}

Add-Type -AssemblyName System.Drawing
$variantFiles = Get-ChildItem -LiteralPath (Join-Path $BatchRoot "cuts") -Recurse -Filter "*.png" | Sort-Object FullName
$dimensions = foreach ($file in $variantFiles) {
  $img = [System.Drawing.Image]::FromFile($file.FullName)
  $row = [pscustomobject]@{
    name = $file.Name
    width = $img.Width
    height = $img.Height
    bytes = $file.Length
    path = $file.FullName
  }
  $img.Dispose()
  $row
}
$dimensions | Export-Csv -LiteralPath (Join-Path $BatchRoot "image_dimensions.csv") -NoTypeInformation -Encoding UTF8

New-ContactSheet -Files $variantFiles -Destination (Join-Path $BatchRoot "contact_sheets\generated_contact_sheet.png")

if (Test-Path -LiteralPath $SelectionPath) {
  $selectionRows = Import-Csv -LiteralPath $SelectionPath
  $selectedDir = Join-Path $BatchRoot "selected"
  New-Directory $selectedDir
  foreach ($row in $selectionRows) {
    if ($row.selected_variant -and $row.selected_variant.Trim() -ne "") {
      $src = Join-Path $BatchRoot ("cuts\{0}\variants\{0}_{1}.png" -f $row.cut_id, $row.selected_variant)
      $destName = $row.selected_filename
      if (-not $destName -or $destName.Trim() -eq "") {
        $destName = "{0}_selected.png" -f $row.cut_id
      }
      $dest = Join-Path $selectedDir $destName
      if (Test-Path -LiteralPath $src) {
        Copy-Item -LiteralPath $src -Destination $dest -Force
      }
    }
  }

  $selectedFiles = Get-ChildItem -LiteralPath $selectedDir -Filter "*.png" -ErrorAction SilentlyContinue | Sort-Object Name
  if ($selectedFiles.Count -gt 0) {
    New-ContactSheet -Files $selectedFiles -Destination (Join-Path $BatchRoot "contact_sheets\selected_contact_sheet.png")
    $zipPath = "$BatchRoot-selected.zip"
    if (Test-Path -LiteralPath $zipPath) {
      Remove-Item -LiteralPath $zipPath -Force
    }
    Compress-Archive -LiteralPath $selectedDir, $SelectionPath, (Join-Path $BatchRoot "contact_sheets\selected_contact_sheet.png") -DestinationPath $zipPath
  }
}

Write-Output "Finalized Higgsfield batch: $BatchRoot"
