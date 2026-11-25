# 一键构建（可选：构建后直接装到手机）
# 用法:  powershell -ExecutionPolicy Bypass -File tools\build.ps1          # 只构建
#        powershell -ExecutionPolicy Bypass -File tools\build.ps1 -Install # 构建并安装到真机
param([switch]$Install)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\env.ps1" | Out-Null

$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
try {
    & 'D:\Android\tools\gradle\gradle-8.14\bin\gradle.bat' assembleDebug
    if ($LASTEXITCODE -ne 0) { throw "构建失败，见上方日志" }

    $apk = Join-Path $root 'app\build\outputs\apk\debug\app-debug.apk'
    Write-Host "`nAPK: $apk" -ForegroundColor Green

    if ($Install) {
        & adb install -r $apk
        & adb shell am start -n com.example.faceapp/.MainActivity
    }
}
finally { Pop-Location }
