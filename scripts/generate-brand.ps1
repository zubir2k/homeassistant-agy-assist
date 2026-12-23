$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Drawing

$RootDir = Split-Path -Parent $PSScriptRoot
$BrandDir = Join-Path $RootDir "custom_components\agy_assist\brand"
New-Item -ItemType Directory -Path $BrandDir -Force | Out-Null

$AgyLogoPath = "C:\Users\Zubir\.gemini\antigravity\brain\f2191ec7-0958-495a-81a3-488b48d74ec8\.user_uploaded\media_1798041637237_cc95e1b4.png"
if (-not (Test-Path $AgyLogoPath)) {
    throw "Antigravity logo not found at $AgyLogoPath"
}

function New-TransparentAgyBitmap([string]$srcPath) {
    $src = New-Object System.Drawing.Bitmap($srcPath)
    $out = New-Object System.Drawing.Bitmap($src.Width, $src.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    for ($y = 0; $y -lt $src.Height; $y++) {
        for ($x = 0; $x -lt $src.Width; $x++) {
            $p = $src.GetPixel($x, $y)
            if ($p.R -gt 244 -and $p.G -gt 244 -and $p.B -gt 244) {
                $out.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(0, 255, 255, 255))
            } else {
                $out.SetPixel($x, $y, $p)
            }
        }
    }
    $src.Dispose()
    return $out
}

$AgyBmp = New-TransparentAgyBitmap $AgyLogoPath

function Add-RoundedRect([System.Drawing.Drawing2D.GraphicsPath]$path, [float]$x, [float]$y, [float]$w, [float]$h, [float]$r) {
    $d = $r * 2
    $path.AddArc($x, $y, $d, $d, 180, 90)
    $path.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $path.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
    $path.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $path.CloseFigure()
}

function Draw-CombinedEmblem([System.Drawing.Graphics]$g, [float]$x, [float]$y, [float]$size, [bool]$dark) {
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic

    # Blue rounded-square background (HA Assist blue)
    $tilePath = New-Object System.Drawing.Drawing2D.GraphicsPath
    Add-RoundedRect $tilePath $x $y $size $size ($size * 0.22)
    $c1 = if ($dark) { [System.Drawing.Color]::FromArgb(255, 3, 155, 229) } else { [System.Drawing.Color]::FromArgb(255, 3, 169, 244) }
    $c2 = if ($dark) { [System.Drawing.Color]::FromArgb(255, 1, 87, 155) } else { [System.Drawing.Color]::FromArgb(255, 2, 119, 189) }
    $rect = New-Object System.Drawing.RectangleF($x, $y, $size, $size)
    $grad = New-Object System.Drawing.Drawing2D.LinearGradientBrush($rect, $c1, $c2, 45.0)
    $g.FillPath($grad, $tilePath)
    $grad.Dispose(); $tilePath.Dispose()

    # Assist speech bubble outline (with top-right gap for the Antigravity A badge)
    $bx = $x + $size * 0.16
    $by = $y + $size * 0.25
    $bw = $size * 0.62
    $bh = $size * 0.44
    $br = $size * 0.08
    $strokeW = $size * 0.068

    $pen = New-Object System.Drawing.Pen([System.Drawing.Color]::White, $strokeW)
    $pen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $pen.EndCap = [System.Drawing.Drawing2D.LineCap]::Round
    $pen.LineJoin = [System.Drawing.Drawing2D.LineJoin]::Round

    $bub = New-Object System.Drawing.Drawing2D.GraphicsPath
    # Start near top-center-right (leaving top-right corner open for Agy logo)
    $bub.AddLine(($bx + $bw * 0.54), $by, ($bx + $br), $by)
    $bub.AddArc($bx, $by, ($br * 2), ($br * 2), 270, -90)
    $bub.AddLine($bx, ($by + $br), $bx, ($by + $bh - $br))
    $bub.AddArc($bx, ($by + $bh - $br * 2), ($br * 2), ($br * 2), 180, -90)
    # Bottom-left speech tail
    $bub.AddLine(($bx + $br), ($by + $bh), ($bx + $bw * 0.22), ($by + $bh))
    $bub.AddLine(($bx + $bw * 0.22), ($by + $bh), ($bx + $bw * 0.22), ($by + $bh + $size * 0.12))
    $bub.AddLine(($bx + $bw * 0.22), ($by + $bh + $size * 0.12), ($bx + $bw * 0.40), ($by + $bh))
    $bub.AddLine(($bx + $bw * 0.40), ($by + $bh), ($bx + $bw - $br), ($by + $bh))
    $bub.AddArc(($bx + $bw - $br * 2), ($by + $bh - $br * 2), ($br * 2), ($br * 2), 90, -90)
    # Right side up to gap below Agy badge
    $bub.AddLine(($bx + $bw), ($by + $bh - $br), ($bx + $bw), ($by + $bh * 0.50))

    $g.DrawPath($pen, $bub)
    $pen.Dispose(); $bub.Dispose()

    # 3 white dots inside bubble
    $dotSize = $size * 0.072
    $dotY = $by + ($bh - $dotSize) / 2
    for ($i = 0; $i -lt 3; $i++) {
        $dotX = $bx + $bw * (0.24 + $i * 0.26) - $dotSize / 2
        $g.FillEllipse([System.Drawing.Brushes]::White, $dotX, $dotY, $dotSize, $dotSize)
    }

    # White circular badge in top-right corner + Antigravity 'A' logo inside
    $badgeSize = $size * 0.36
    $badgeX = $x + $size * 0.55
    $badgeY = $y + $size * 0.11
    $g.FillEllipse([System.Drawing.Brushes]::White, $badgeX, $badgeY, $badgeSize, $badgeSize)

    $agySize = $badgeSize * 0.74
    $agyX = $badgeX + ($badgeSize - $agySize) / 2
    $agyY = $badgeY + ($badgeSize - $agySize) / 2
    $g.DrawImage($AgyBmp, $agyX, $agyY, $agySize, $agySize)
}

function Save-Icon([string]$filePath, [int]$size, [bool]$dark) {
    $bmp = New-Object System.Drawing.Bitmap($size, $size, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::Transparent)
    $pad = $size * 0.06
    Draw-CombinedEmblem $g $pad $pad ($size - $pad * 2) $dark
    $g.Dispose()
    $bmp.Save($filePath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

function Save-Logo([string]$filePath, [int]$w, [int]$h, [bool]$dark) {
    $bmp = New-Object System.Drawing.Bitmap($w, $h, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.Clear([System.Drawing.Color]::Transparent)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit

    $iconSize = $h * 0.80
    $pad = $h * 0.10
    Draw-CombinedEmblem $g $pad $pad $iconSize $dark

    $titleColor = if ($dark) { [System.Drawing.Color]::FromArgb(255, 240, 246, 252) } else { [System.Drawing.Color]::FromArgb(255, 31, 35, 40) }
    $subColor = if ($dark) { [System.Drawing.Color]::FromArgb(255, 139, 148, 158) } else { [System.Drawing.Color]::FromArgb(255, 89, 99, 110) }
    $titleBrush = New-Object System.Drawing.SolidBrush($titleColor)
    $subBrush = New-Object System.Drawing.SolidBrush($subColor)

    $titleFont = New-Object System.Drawing.Font("Segoe UI", ($h * 0.24), [System.Drawing.FontStyle]::Bold, [System.Drawing.GraphicsUnit]::Pixel)
    $subFont = New-Object System.Drawing.Font("Segoe UI", ($h * 0.15), [System.Drawing.FontStyle]::Regular, [System.Drawing.GraphicsUnit]::Pixel)

    $textX = $pad + $iconSize + ($h * 0.12)
    $g.DrawString("Antigravity", $titleFont, $titleBrush, $textX, ($h * 0.23))
    $g.DrawString("Assist", $subFont, $subBrush, $textX, ($h * 0.54))

    $titleFont.Dispose(); $subFont.Dispose(); $titleBrush.Dispose(); $subBrush.Dispose()
    $g.Dispose()
    $bmp.Save($filePath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
}

Save-Icon (Join-Path $BrandDir "icon.png") 256 $false
Save-Icon (Join-Path $BrandDir "icon@2x.png") 512 $false
Save-Icon (Join-Path $BrandDir "dark_icon.png") 256 $true
Save-Icon (Join-Path $BrandDir "dark_icon@2x.png") 512 $true

Save-Logo (Join-Path $BrandDir "logo.png") 512 192 $false
Save-Logo (Join-Path $BrandDir "logo@2x.png") 1024 384 $false
Save-Logo (Join-Path $BrandDir "dark_logo.png") 512 192 $true
Save-Logo (Join-Path $BrandDir "dark_logo@2x.png") 1024 384 $true

$AgyBmp.Dispose()

# Also export 256x256 app.ico for AgyAssistBridge.exe (PNG-encoded ICO)
$TrayDir = Join-Path $RootDir "bridge\tray"
if (Test-Path $TrayDir) {
    $icoPath = Join-Path $TrayDir "app.ico"
    $pngBytes = [System.IO.File]::ReadAllBytes((Join-Path $BrandDir "icon.png"))
    $ms = New-Object System.IO.MemoryStream
    $bw = New-Object System.IO.BinaryWriter($ms)
    $bw.Write([UInt16]0)                  # reserved
    $bw.Write([UInt16]1)                  # type: ICO
    $bw.Write([UInt16]1)                  # count: 1 image
    $bw.Write([byte]0)                    # width: 0 = 256px
    $bw.Write([byte]0)                    # height: 0 = 256px
    $bw.Write([byte]0)                    # color count
    $bw.Write([byte]0)                    # reserved
    $bw.Write([UInt16]1)                  # planes
    $bw.Write([UInt16]32)                 # bpp
    $bw.Write([UInt32]$pngBytes.Length)   # image data size
    $bw.Write([UInt32]22)                 # offset (6 + 16)
    $bw.Write($pngBytes)
    $bw.Flush()
    [System.IO.File]::WriteAllBytes($icoPath, $ms.ToArray())
    $bw.Dispose(); $ms.Dispose()
}

# Render visual preview sheet (Light + Dark)
$previewPath = "C:\Users\Zubir\.gemini\antigravity\brain\f2191ec7-0958-495a-81a3-488b48d74ec8\brand_preview.png"
$preview = New-Object System.Drawing.Bitmap(900, 420)
$pg = [System.Drawing.Graphics]::FromImage($preview)
$pg.Clear([System.Drawing.Color]::FromArgb(255, 245, 247, 250))

$darkRect = New-Object System.Drawing.Rectangle(0, 210, 900, 210)
$darkBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(255, 17, 24, 39))
$pg.FillRectangle($darkBrush, $darkRect)

$lightIcon = [System.Drawing.Image]::FromFile((Join-Path $BrandDir "icon.png"))
$lightLogo = [System.Drawing.Image]::FromFile((Join-Path $BrandDir "logo.png"))
$darkIcon = [System.Drawing.Image]::FromFile((Join-Path $BrandDir "dark_icon.png"))
$darkLogo = [System.Drawing.Image]::FromFile((Join-Path $BrandDir "dark_logo.png"))

$pg.DrawImage($lightIcon, 40, 40, 128, 128)
$pg.DrawImage($lightLogo, 220, 45, 360, 135)
$pg.DrawImage($darkIcon, 40, 250, 128, 128)
$pg.DrawImage($darkLogo, 220, 255, 360, 135)

$lightIcon.Dispose(); $lightLogo.Dispose(); $darkIcon.Dispose(); $darkLogo.Dispose()
$darkBrush.Dispose()
$pg.Dispose()
$preview.Save($previewPath, [System.Drawing.Imaging.ImageFormat]::Png)
$preview.Dispose()

Write-Host "Generated Assist-bubble + Agy-corner brand PNGs and preview at $previewPath" -ForegroundColor Green
