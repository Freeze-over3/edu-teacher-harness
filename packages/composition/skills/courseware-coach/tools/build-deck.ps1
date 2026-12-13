param(
  [string]$DeckPath = '',
  [string]$OutPath = '',
  [switch]$NoAnim,
  [switch]$SkipReveal
)
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $DeckPath) { $DeckPath = Join-Path $base 'deck.json' }
if (-not $OutPath) { $OutPath = Join-Path $base 'deck-out.pptx' }
$deck = Get-Content -Raw -Encoding UTF8 $DeckPath | ConvertFrom-Json
$th = $deck.theme
if ($env:DECK_SERIF) { $th.serifFont = $env:DECK_SERIF }
if ($env:DECK_SANS) { $th.sansFont = $env:DECK_SANS }
$artDir = Join-Path $base 'art\ready'

function HexRgb($hex) {
  $r = [Convert]::ToInt32($hex.Substring(0,2),16)
  $g = [Convert]::ToInt32($hex.Substring(2,2),16)
  $b = [Convert]::ToInt32($hex.Substring(4,2),16)
  return ($b * 65536) + ($g * 256) + $r
}
$pal = @{}
foreach ($p in $th.palette.PSObject.Properties) { $pal[$p.Name] = HexRgb $p.Value }

function New-PptApp {
  foreach ($id in @('PowerPoint.Application','KWPP.Application','WPP.Application')) {
    try {
      $app = New-Object -ComObject $id
      if ($app -ne $null) { $script:AppId = $id; return $app }
    } catch { }
  }
  throw 'POWERPOINT_COM_NOT_AVAILABLE'
}

function Set-Box($sh, $fill, $line, $weight) {
  if ($fill -eq $null) { $sh.Fill.Visible = 0 } else { $sh.Fill.Solid(); $sh.Fill.ForeColor.RGB = $fill }
  if ($line -eq $null) { $sh.Line.Visible = 0 } else {
    $sh.Line.Visible = -1
    $sh.Line.ForeColor.RGB = $line
    $sh.Line.Weight = [single]$weight
  }
  try { $sh.Shadow.Visible = 0 } catch { }
  return $sh
}

function Add-Text($slide, $b) {
  $tb = $slide.Shapes.AddTextbox(1, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
  $tb.TextFrame.WordWrap = -1
  $tb.TextFrame.TextRange.Text = [string]$b.t
  $tr = $tb.TextFrame.TextRange
  $name = $b.font
  if ($name -eq 'serif') { $name = $th.serifFont } else { $name = $th.sansFont }
  $tr.Font.Name = $name
  $tr.Font.Size = [single]$b.size
  if ($b.bold) { $tr.Font.Bold = -1 } else { $tr.Font.Bold = 0 }
  $tr.Font.Color.RGB = $pal[$b.color]
  $al = 1
  if ($b.align -eq 'c') { $al = 2 } elseif ($b.align -eq 'r') { $al = 3 }
  $tr.ParagraphFormat.Alignment = $al
  $tb.TextFrame.VerticalAnchor = 1
  $tb.TextFrame.MarginLeft = 0
  $tb.TextFrame.MarginRight = 0
  $tb.TextFrame.MarginTop = 0
  $tb.TextFrame.MarginBottom = 0
  return $tb
}

function Measure-TextWidth($slide, $text, $fontName, $size) {
  $tb = $slide.Shapes.AddTextbox(1, [single]0, [single]0, [single]4000, [single]120)
  $tb.TextFrame.WordWrap = 0
  $tb.TextFrame.TextRange.Text = $text
  $tr = $tb.TextFrame.TextRange
  $tr.Font.Name = $fontName
  $tr.Font.Size = [single]$size
  $tb.TextFrame.MarginLeft = 0
  $tb.TextFrame.MarginRight = 0
  $tb.TextFrame.MarginTop = 0
  $tb.TextFrame.MarginBottom = 0
  $w = 0.0
  try { $w = [double]$tr.BoundWidth } catch { $w = 0 }
  if ($w -le 0) {
    $w = 0.0
    foreach ($ch in $text.ToCharArray()) { if ([int]$ch -lt 128) { $w += 0.56 } else { $w += 1.0 } }
    $w = $w * $size
  }
  try { $tb.Delete() } catch { }
  return $w
}

function Add-Block($slide, $b) {
  if ($b.type -eq 'text') { return (Add-Text $slide $b) }
  if ($b.type -eq 'mark') {
    $tb = Add-Text $slide $b
    $name = $b.font
    if ($name -eq 'serif') { $name = $th.serifFont } else { $name = $th.sansFont }
    $full = [string]$b.t
    $idx = $full.IndexOf([string]$b.mark)
    if ($idx -lt 0) { return $tb }
    $preW = Measure-TextWidth $slide $full.Substring(0, $idx) $name $b.size
    $mkW = Measure-TextWidth $slide ([string]$b.mark) $name $b.size
    $mh = [double]$b.size * 1.30
    $rect = $slide.Shapes.AddShape(1, [single]([double]$b.x + $preW), [single]([double]$b.y + 2), [single]$mkW, [single]$mh)
    $mc = $pal[$b.markColor]
    if ($mc -eq $null) { $mc = $pal['cinnabar'] }
    return (Set-Box $rect $null $mc $b.weight)
  }
  if ($b.type -eq 'rect') {
    $sh = $slide.Shapes.AddShape(1, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
    return (Set-Box $sh $pal[$b.color] $null 0)
  }
  if ($b.type -eq 'line') {
    $ln = $slide.Shapes.AddLine([single]$b.x, [single]$b.y, [single]($b.x + $b.w), [single]$b.y)
    $ln.Line.ForeColor.RGB = $pal[$b.color]
    $lw = 1.0
    if ($b.weight) { $lw = [double]$b.weight }
    $ln.Line.Weight = [single]$lw
    if ($b.dash) { try { $ln.Line.DashStyle = 4 } catch { } }
    try { $ln.Shadow.Visible = 0 } catch { }
    return $ln
  }
  if ($b.type -eq 'dot') {
    $sh = $slide.Shapes.AddShape(9, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
    $dc = $pal[$b.color]
    if ($dc -eq $null) { $dc = $pal['cinnabar'] }
    return (Set-Box $sh $dc $null 0)
  }
  if ($b.type -eq 'panel') {
    $sh = $slide.Shapes.AddShape(5, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
    $fill = $null
    if ($b.fill -eq 'white') { $fill = $pal['white'] }
    elseif ($b.fill -eq 'navySoft') { $fill = $pal['navySoft'] }
    elseif ($b.fill -eq 'cinnabarSoft') { $fill = $pal['cinnabarSoft'] }
    elseif ($b.fill) { $fill = $pal[$b.fill] }
    $ln = $null
    if ($b.line) { $ln = $pal[$b.line] }
    return (Set-Box $sh $fill $ln $b.weight)
  }
  if ($b.type -eq 'arrow') {
    $sh = $slide.Shapes.AddShape(33, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
    $ac = $pal[$b.color]
    if ($ac -eq $null) { $ac = $pal['cinnabar'] }
    $res = (Set-Box $sh $ac $null 0)
    if ($b.dir -eq 'down') { try { $res.Rotation = 90 } catch { } }
    elseif ($b.dir -eq 'left') { try { $res.Rotation = 180 } catch { } }
    elseif ($b.dir -eq 'up') { try { $res.Rotation = 270 } catch { } }
    if ($b.angle) { try { $res.Rotation = [single]([double]$b.angle) } catch { } }
    return $res
  }
  if ($b.type -eq 'poly') {
    $pts = $b.points
    $last = $null
    for ($i = 0; $i -lt $pts.Count - 1; $i++) {
      $x1 = [double]$pts[$i][0]
      $y1 = [double]$pts[$i][1]
      $x2 = [double]$pts[$i+1][0]
      $y2 = [double]$pts[$i+1][1]
      $ln = $slide.Shapes.AddLine([single]$x1, [single]$y1, [single]$x2, [single]$y2)
      $pc = $pal[$b.color]
      if ($pc -eq $null) { $pc = $pal['cinnabar'] }
      $ln.Line.ForeColor.RGB = $pc
      $pw = 2.0
      if ($b.weight) { $pw = [double]$b.weight }
      $ln.Line.Weight = [single]$pw
      try { $ln.Shadow.Visible = 0 } catch { }
      $last = $ln
    }
    return $last
  }
  if ($b.type -eq 'box') {
    $sh = $slide.Shapes.AddShape(1, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
    $fill = $null
    if ($b.fill -eq 'white') { $fill = $pal['white'] }
    return (Set-Box $sh $fill $pal[$b.line] $b.weight)
  }
  if ($b.type -eq 'oval') {
    $sh = $slide.Shapes.AddShape(9, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h)
    return (Set-Box $sh $null $pal[$b.line] $b.weight)
  }
  if ($b.type -eq 'image') {
    $p = Join-Path $artDir ($b.art + '.jpg')
    if (-not (Test-Path -LiteralPath $p)) { $p = Join-Path $artDir ($b.art + '.png') }
    if (Test-Path -LiteralPath $p) {
      return ($slide.Shapes.AddPicture($p, 0, -1, [single]$b.x, [single]$b.y, [single]$b.w, [single]$b.h))
    }
  }
  return $null
}

$app = New-PptApp
Write-Output ('APP=' + $script:AppId)
$pres = $null
try {
  $pres = $app.Presentations.Add($true)
  $pres.PageSetup.SlideWidth = [single]$th.width
  $pres.PageSetup.SlideHeight = [single]$th.height
  foreach ($pg in $deck.pages) {
    $slide = $pres.Slides.Add($pres.Slides.Count + 1, 12)
    $bg = $slide.Shapes.AddShape(1, [single]0, [single]0, [single]$th.width, [single]$th.height)
    Set-Box $bg $pal['paper'] $null 0 | Out-Null
    $anim = @()
    foreach ($b in $pg.blocks) {
      if ($SkipReveal -and $b.click) { continue }
      $sh = Add-Block $slide $b
      if ($sh -ne $null -and $b.click) { $anim += (New-Object PSObject -Property @{ k = [int]$b.click; sh = $sh }) }
    }
    if (-not $pg.noFooter) {
      $ft = $slide.Shapes.AddTextbox(1, [single]72, [single]498, [single]400, [single]22)
      $ft.TextFrame.TextRange.Text = [string]$th.footerText
      $ft.TextFrame.TextRange.Font.Name = $th.sansFont
      $ft.TextFrame.TextRange.Font.Size = [single]12
      $ft.TextFrame.TextRange.Font.Color.RGB = $pal['grey']
      $ft.TextFrame.MarginLeft = 0
      $ft.TextFrame.MarginTop = 0
      $pn = $slide.Shapes.AddTextbox(1, [single]780, [single]498, [single]108, [single]22)
      $pn.TextFrame.TextRange.Text = ([string]$pg.no + ' / ' + [string]$deck.meta.total)
      $pn.TextFrame.TextRange.Font.Name = $th.sansFont
      $pn.TextFrame.TextRange.Font.Size = [single]12
      $pnColor = $pal['grey']
      if ($pg.footerLight) { $pnColor = $pal['white'] }
      $pn.TextFrame.TextRange.Font.Color.RGB = $pnColor
      $pn.TextFrame.TextRange.ParagraphFormat.Alignment = 3
      $pn.TextFrame.MarginLeft = 0
      $pn.TextFrame.MarginTop = 0
    }
    if (-not $NoAnim -and $anim.Count -gt 0) {
      $sorted = $anim | Sort-Object k
      foreach ($pair in $sorted) {
        try {
          $eff = $slide.TimeLine.MainSequence.AddEffect($pair.sh, 10, 0, 1)
          $eff.Timing.Duration = 0.5
        } catch { Write-Output ('ANIM_FAIL slide=' + $pg.no) }
      }
    }
  }
  if (Test-Path -LiteralPath $OutPath) { Write-Output 'OVERWRITE=1' }
  $pres.SaveAs($OutPath, 24)
  Write-Output ('PPTX=' + $OutPath)
  Write-Output ('SLIDES=' + $pres.Slides.Count)
  Write-Output 'done'
}
finally {
  if ($pres -ne $null) { try { $pres.Close() } catch { } }
  try { $app.Quit() } catch { }
}