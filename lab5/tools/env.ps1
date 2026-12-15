# 在当前 PowerShell 会话里加载实验环境变量（用点号调用：. .\tools\env.ps1）
$env:JAVA_HOME        = 'D:\Android\android-studio\jbr'
$env:ANDROID_HOME     = 'D:\Android\Sdk'
$env:ANDROID_SDK_ROOT = 'D:\Android\Sdk'

$dirs = @(
    'D:\Android\Sdk\platform-tools',
    'D:\Android\Sdk\cmdline-tools\latest\bin',
    'D:\Android\android-studio\bin',
    'D:\Android\tools\MinGit\cmd',
    'D:\Android\venvs\facelab\Scripts'
)
foreach ($d in $dirs) {
    if (($env:PATH -split ';') -notcontains $d) { $env:PATH = "$d;$env:PATH" }
}

Write-Host "JAVA_HOME = $env:JAVA_HOME" -ForegroundColor Cyan
Write-Host "ANDROID_HOME = $env:ANDROID_HOME" -ForegroundColor Cyan
Write-Host ("java  : " + (& java -version 2>&1 | Select-Object -First 1)) -ForegroundColor DarkGray
Write-Host ("adb   : " + (& adb version 2>&1 | Select-Object -First 1)) -ForegroundColor DarkGray
Write-Host ("python: " + (& python -V 2>&1)) -ForegroundColor DarkGray
