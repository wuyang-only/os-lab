param(
    [string]$Adb = "D:\Android\Sdk\platform-tools\adb.exe",
    [string]$Package = "com.example.faceapp",
    [int[]]$Pools = @(1, 2, 4),
    [int]$Runs = 3,
    [int]$WarmupSec = 6,
    [int]$MeasureSec = 15,
    [string]$OutDir = "D:\android_AI_facial_recognition\docs\thread_pool_runs",
    [string]$SummaryCsv = "D:\android_AI_facial_recognition\docs\thread_pool_metrics.csv"
)

$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Invoke-Adb {
    param([string]$Args)
    & $Adb shell $Args 2>$null
}

function Set-PoolPrefs {
    param([int]$Pool)
    & $Adb shell am force-stop $Package 2>$null | Out-Null
    $xml = @"
<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <boolean name="dual" value="true" />
    <boolean name="bounded" value="true" />
    <int name="pool" value="$Pool" />
    <int name="det_size" value="320" />
    <int name="skip" value="1" />
    <string name="transport">shm</string>
    <float name="rec_threshold" value="0.4" />
</map>
"@
    $b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($xml))
    & $Adb shell "run-as $Package sh -c 'echo $b64 | base64 -d > shared_prefs/facelab_prefs.xml'" 2>$null | Out-Null
}

function Get-AppCpu {
    $out = & $Adb shell "top -b -n 1 -o PID,%CPU,ARGS" 2>$null
    $ai = 0.0
    $main = 0.0
    foreach ($line in $out) {
        if ($line -match 'com\.example\.faceapp') {
            $m = [regex]::Match($line, '^\s*(\d+)\s+([0-9.]+)\s+(.+)$')
            if ($m.Success) {
                $cpu = [double]$m.Groups[2].Value
                $argsText = $m.Groups[3].Value
                if ($argsText.StartsWith($Package + ":ai")) { $ai += $cpu }
                elseif ($argsText.StartsWith($Package)) { $main += $cpu }
            }
        }
    }
    return [pscustomobject]@{ Ai = $ai; Main = $main; Total = $ai + $main }
}

function Get-GfxStats {
    $out = & $Adb shell "dumpsys gfxinfo $Package" 2>$null
    $total = 0; $janky = 0; $jankyPct = 0.0; $p95 = 0
    foreach ($line in $out) {
        if ($line -match 'Total frames rendered:\s*(\d+)') { $total = [int]$Matches[1] }
        elseif ($line -match 'Janky frames:\s*(\d+)\s*\(([0-9.]+)%\)') { $janky = [int]$Matches[1]; $jankyPct = [double]$Matches[2] }
        elseif ($line -match '95th percentile:\s*(\d+)ms') { $p95 = [int]$Matches[1] }
    }
    return [pscustomobject]@{ TotalFrames = $total; Janky = $janky; JankyPct = $jankyPct; P95Ms = $p95 }
}

function Get-CsvLineCount {
    param([string]$FileName)
    $path = "/sdcard/Android/data/$Package/files/$FileName"
    $out = & $Adb shell "wc -l $path" 2>$null
    if ($out -match '^\s*(\d+)') { return [int]$Matches[1] }
    return 0
}

$rows = New-Object System.Collections.Generic.List[object]

foreach ($pool in $Pools) {
    for ($run = 1; $run -le $Runs; $run++) {
        Write-Host "=== pool=$pool run=$run ==="
        Set-PoolPrefs -Pool $pool

        # delete previous run files (app is stopped)
        & $Adb shell "rm -f /sdcard/Android/data/$Package/files/frame_trace.csv /sdcard/Android/data/$Package/files/ipc_trace.csv" 2>$null | Out-Null

        & $Adb shell am start -n "$Package/.MainActivity" 2>$null | Out-Null
        Start-Sleep -Seconds $WarmupSec
        & $Adb shell "dumpsys gfxinfo $Package reset" 2>$null | Out-Null

        $startRows = Get-CsvLineCount -FileName "frame_trace.csv"
        $cpuSamples = @()
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        while ($sw.Elapsed.TotalSeconds -lt $MeasureSec) {
            $cpuSamples += Get-AppCpu
            Start-Sleep -Seconds 2
        }
        $sw.Stop()
        $endRows = Get-CsvLineCount -FileName "frame_trace.csv"
        $gfx = Get-GfxStats

        & $Adb shell screencap -p "/sdcard/tm_p${pool}_r${run}.png" 2>$null | Out-Null
        & $Adb pull "/sdcard/tm_p${pool}_r${run}.png" (Join-Path $OutDir "p${pool}_r${run}.png") 2>$null | Out-Null
        & $Adb pull "/sdcard/Android/data/$Package/files/frame_trace.csv" (Join-Path $OutDir "p${pool}_r${run}_frame.csv") 2>$null | Out-Null
        & $Adb pull "/sdcard/Android/data/$Package/files/ipc_trace.csv" (Join-Path $OutDir "p${pool}_r${run}_ipc.csv") 2>$null | Out-Null

        $aiCpu = if ($cpuSamples.Count) { [math]::Round((($cpuSamples | Measure-Object -Property Ai -Average).Average), 1) } else { 0 }
        $mainCpu = if ($cpuSamples.Count) { [math]::Round((($cpuSamples | Measure-Object -Property Main -Average).Average), 1) } else { 0 }
        $totalCpu = if ($cpuSamples.Count) { [math]::Round((($cpuSamples | Measure-Object -Property Total -Average).Average), 1) } else { 0 }

        $faceFrames = 0
        $frameRows = 0
        $csvPath = Join-Path $OutDir "p${pool}_r${run}_frame.csv"
        if (Test-Path $csvPath) {
            $frameData = Import-Csv $csvPath
            $frameRows = @($frameData).Count
            $faceFrames = @($frameData | Where-Object { [int]$_.face_count -ge 1 }).Count
        }
        $frames = [math]::Max(0, $endRows - $startRows)
        $fps = if ($sw.Elapsed.TotalSeconds -gt 0) { [math]::Round($frames / $sw.Elapsed.TotalSeconds, 2) } else { 0 }

        $row = [pscustomobject]@{
            pool = $pool
            run = $run
            frames = $frames
            elapsed_s = [math]::Round($sw.Elapsed.TotalSeconds, 2)
            fps = $fps
            ai_cpu_pct = $aiCpu
            main_cpu_pct = $mainCpu
            app_cpu_pct = $totalCpu
            cpu_samples = $cpuSamples.Count
            gfx_total_frames = $gfx.TotalFrames
            gfx_janky_frames = $gfx.Janky
            gfx_janky_pct = $gfx.JankyPct
            gfx_p95_ms = $gfx.P95Ms
            face_frames = $faceFrames
            frame_csv_rows = $frameRows
        }
        $rows.Add($row)
        $row | Format-List | Out-Host
    }
}

$rows | Export-Csv -Path $SummaryCsv -NoTypeInformation -Encoding UTF8
Write-Host "summary saved: $SummaryCsv"
