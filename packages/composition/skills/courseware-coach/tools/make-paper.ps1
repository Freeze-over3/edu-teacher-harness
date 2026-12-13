$ErrorActionPreference='Stop'
$base = Split-Path -Parent $MyInvocation.MyCommand.Path
Add-Type -AssemblyName System.Drawing
$w=1280;$h=720
$bmp=New-Object System.Drawing.Bitmap($w,$h)
$g=[System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.Clear([System.Drawing.ColorTranslator]::FromHtml('#FAF6EE'))
$rnd=New-Object System.Random(71207)
$tints=@(
  [System.Drawing.Color]::FromArgb(3,186,168,138),
  [System.Drawing.Color]::FromArgb(3,160,170,182),
  [System.Drawing.Color]::FromArgb(2,206,194,166)
)
for($i=0;$i -lt 34;$i++){
  $x=$rnd.Next(0,$w); $y=$rnd.Next(0,$h)
  $r=$rnd.Next(120,300)
  $c=$tints[$rnd.Next(0,$tints.Count)]
  $br=New-Object System.Drawing.SolidBrush($c)
  $g.FillEllipse($br,($x-$r),($y-$r),($r*2),($r*2))
  $br.Dispose()
}
for($i=0;$i -lt 260;$i++){
  $x=$rnd.Next(0,$w); $y=$rnd.Next(0,$h)
  $r=$rnd.Next(2,5)
  $c=[System.Drawing.Color]::FromArgb($rnd.Next(4,7),172,162,142)
  $br=New-Object System.Drawing.SolidBrush($c)
  $g.FillEllipse($br,($x-$r),($y-$r),($r*2),($r*2))
  $br.Dispose()
}
for($i=0;$i -lt 220;$i++){
  $x=$rnd.Next(0,$w); $y=$rnd.Next(0,$h)
  $len=$rnd.Next(40,170)
  $th=$rnd.Next(1,2)
  $c=[System.Drawing.Color]::FromArgb($rnd.Next(3,6),178,168,148)
  $br=New-Object System.Drawing.SolidBrush($c)
  $g.FillRectangle($br,$x,$y,$len,$th)
  $br.Dispose()
}
$out="F:/minimax/.minimax/sessions/mvs_a45456e899e34cb79410a1adaad15e4f/workspace/art/ready/paper.jpg"
$enc=[System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$ep=New-Object System.Drawing.Imaging.EncoderParameters(1)
$ep.Param[0]=New-Object System.Drawing.Imaging.EncoderParameter([System.Drawing.Imaging.Encoder]::Quality,94L)
$bmp.Save($out,$enc,$ep)
$g.Dispose(); $bmp.Dispose()
Write-Output ('PAPER bytes=' + (Get-Item $out).Length)
