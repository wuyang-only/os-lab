# 实验环境自检脚本（Windows / PowerShell）
# 用法:  powershell -ExecutionPolicy Bypass -File tools\check_env.ps1

$ErrorActionPreference = 'SilentlyContinue'
$ok = 0; $fail = 0

$STUDIO = 'D:\Android\android-studio'
$SDK    = 'D:\Android\Sdk'
$VENV   = 'D:\Android\venvs\facelab'
$GIT    = 'D:\Android\tools\MinGit\cmd\git.exe'
$GRADLE = 'D:\Android\tools\gradle\gradle-8.14'

# 强制使用 Android Studio 自带 JDK，避免系统 JDK 8 干扰
$env:JAVA_HOME = "$STUDIO\jbr"
$env:ANDROID_HOME = $SDK
$env:ANDROID_SDK_ROOT = $SDK

function Check($name, [string]$cmd, $expect) {
    $r = (cmd /c "$cmd 2>&1" | Out-String).Trim()
    if ($r -match $expect) {
        Write-Host ("  [OK]   {0,-24} {1}" -f $name, (($r -split "`r?`n")[0].Trim())) -ForegroundColor Green
        $script:ok++
    } else {
        Write-Host ("  [FAIL] {0,-24} {1}" -f $name, (($r -split "`r?`n")[0].Trim())) -ForegroundColor Red
        $script:fail++
    }
}

Write-Host "`n=== 1. 基础工具 ===" -ForegroundColor Cyan
Check 'Git'        "$GIT --version" 'git version'
Check 'JDK (JBR)'  "`"$STUDIO\jbr\bin\java.exe`" -version" 'version "(17|18|19|2[0-9])'
Check 'ADB'        "`"$SDK\platform-tools\adb.exe`" version" 'Android Debug Bridge'
Check 'sdkmanager' "`"$SDK\cmdline-tools\latest\bin\sdkmanager.bat`" --version" '[0-9]+\.[0-9]+'
if (Test-Path "$GRADLE\lib\gradle-launcher-8.14.jar") {
    Write-Host "  [OK]   Gradle                   Gradle 8.14 (distribution)" -ForegroundColor Green; $ok++
} else { Write-Host "  [FAIL] Gradle                  distribution 缺失" -ForegroundColor Red; $fail++ }

Write-Host "`n=== 2. Android SDK 组件 ===" -ForegroundColor Cyan
foreach ($p in @('platform-tools', 'platforms\android-36', 'build-tools\36.0.0', 'cmdline-tools\latest', 'licenses')) {
    if (Test-Path (Join-Path $SDK $p)) { Write-Host ("  [OK]   {0}" -f $p) -ForegroundColor Green; $ok++ }
    else { Write-Host ("  [FAIL] 缺失: {0}" -f $p) -ForegroundColor Red; $fail++ }
}

Write-Host "`n=== 3. Android Studio ===" -ForegroundColor Cyan
if (Test-Path "$STUDIO\bin\studio64.exe") {
    $v = (Get-Content "$STUDIO\product-info.json" -Raw | ConvertFrom-Json).version
    Write-Host "  [OK]   Android Studio $v" -ForegroundColor Green; $ok++
} else { Write-Host "  [FAIL] Android Studio 缺失" -ForegroundColor Red; $fail++ }

Write-Host "`n=== 4. Python 模型工具链 ===" -ForegroundColor Cyan
if (Test-Path "$VENV\Scripts\python.exe") {
    Write-Host ("  [OK]   venv {0}" -f (& "$VENV\Scripts\python.exe" -V 2>&1)) -ForegroundColor Green; $ok++
    $have = & "$VENV\Scripts\python.exe" -c "import importlib.util as u; print(','.join(m for m in ['numpy','cv2','onnx','onnxruntime','onnxsim','pandas','matplotlib','torch'] if u.find_spec(m)))" 2>&1
    foreach ($m in 'numpy', 'cv2', 'onnx', 'onnxruntime', 'onnxsim', 'pandas', 'matplotlib', 'torch') {
        if ($have -match "\b$m\b") { Write-Host ("  [OK]   python: {0}" -f $m) -ForegroundColor Green; $ok++ }
        else { Write-Host ("  [WARN] python: {0} 未安装" -f $m) -ForegroundColor Yellow }
    }
} else { Write-Host "  [FAIL] venv 缺失" -ForegroundColor Red; $fail++ }

Write-Host "`n=== 5. 工程 ===" -ForegroundColor Cyan
$apk = 'D:\android_AI_facial_recognition\app\build\outputs\apk\debug\app-debug.apk'
if (Test-Path $apk) {
    Write-Host ("  [OK]   已构建 APK {0:N1} MB" -f ((Get-Item $apk).Length / 1MB)) -ForegroundColor Green; $ok++
} else { Write-Host "  [WARN] 尚未构建 APK（运行 tools\build.ps1）" -ForegroundColor Yellow }

Write-Host "`n=== 6. 真机 ===" -ForegroundColor Cyan
$dev = cmd /c "`"$SDK\platform-tools\adb.exe`" devices 2>&1" | Select-String -Pattern "\sdevice$"
if ($dev) { Write-Host ("  [OK]   " + ($dev -join '; ')) -ForegroundColor Green; $ok++ }
else { Write-Host "  [WARN] 未检测到已授权的真机：打开 USB 调试并在手机上点“允许”" -ForegroundColor Yellow }

Write-Host "`n=== 7. 环境变量 ===" -ForegroundColor Cyan
foreach ($v in 'ANDROID_HOME', 'ANDROID_SDK_ROOT') {
    $val = [Environment]::GetEnvironmentVariable($v, 'User')
    if ($val) { Write-Host ("  [OK]   {0} = {1}" -f $v, $val) -ForegroundColor Green; $ok++ }
    else { Write-Host ("  [FAIL] {0} 未设置（重新打开终端后再试）" -f $v) -ForegroundColor Red; $fail++ }
}

Write-Host "`n----------------------------------------"
Write-Host ("通过 {0} 项，失败 {1} 项" -f $ok, $fail) -ForegroundColor $(if ($fail -eq 0) { 'Green' } else { 'Yellow' })
