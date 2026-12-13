param([string]$InputImage, [switch]$Layout, [string]$Language, [switch]$Batch)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.IRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null=[Windows.Media.Ocr.OcrResult,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.SoftwareBitmap,Windows.Foundation,ContentType=WindowsRuntime]
$asTask=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {$_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function AwaitResult($Operation,$ResultType) {
    $task=$asTask.MakeGenericMethod($ResultType).Invoke($null,@($Operation))
    $task.GetAwaiter().GetResult()
}
$ocr=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($Language) {
    $lang = [Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]::new($Language)
    $override = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
    if ($override) { $ocr = $override }
}
$images = if ($Batch) { Get-Content -LiteralPath $InputImage -Encoding UTF8 } else { $InputImage }
foreach ($image in $images) {
    $file=AwaitResult ([Windows.Storage.StorageFile]::GetFileFromPathAsync($image)) ([Windows.Storage.StorageFile])
    $stream=AwaitResult ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    try {
        $decoder=AwaitResult ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap=AwaitResult ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        try { $result=AwaitResult ($ocr.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult]) }
        finally { $bitmap.Dispose() }
    } finally { $stream.Dispose() }
    [Console]::OutputEncoding=New-Object System.Text.UTF8Encoding($false)
    if ($Layout) {
        $lines = @(foreach ($line in $result.Lines) {
            $words = @(foreach ($word in $line.Words) {
                $box = $word.BoundingRect
                ,@($word.Text, $box.X, $box.Y, $box.Width, $box.Height)
            })
            @{words = $words}
        })
        ConvertTo-Json -InputObject $lines -Depth 5 -Compress
    } else {
        $result.Lines | ForEach-Object { $_.Text }
    }
}
