# 从极氪 App 的 logcat 输出中提取最新的 jwtToken（免 root，需 USB 调试已授权）
# App 启动时会把 jwtToken 明文打进日志（tag: hwj, urlPath===https://...?token=eyJ...）
# 用法（在项目根目录）:
#   powershell -File dev\grab_token.ps1            # 从当前 logcat 缓冲区取最新一条
#   powershell -File dev\grab_token.ps1 -Restart   # 先重启 App 再取（缓冲区被刷掉时用）
param([switch]$Restart)

$adb = Join-Path $env:LOCALAPPDATA 'Android\Sdk\platform-tools\adb.exe'
if (-not (Test-Path $adb)) { Write-Error "找不到 adb: $adb"; exit 1 }

if ($Restart) {
    & $adb shell am force-stop com.zeekrlife.mobile
    Start-Sleep -Seconds 1
    & $adb shell monkey -p com.zeekrlife.mobile -c android.intent.category.LAUNCHER 1 | Out-Null
    Write-Output '已重启极氪 App，等待日志...'
    Start-Sleep -Seconds 8
}

$line = & $adb logcat -d |
    Select-String -Pattern 'urlPath.+\?token=(eyJ[\w-]+\.[\w-]+\.[\w-]+)' |
    Select-Object -Last 1
if (-not $line) {
    Write-Error 'logcat 中没有找到 token，请先启动极氪 App（或加 -Restart）'
    exit 1
}

$token = $line.Matches[0].Groups[1].Value
Set-Content 'dev\jwt_token.txt' $token -NoNewline
Write-Output "已写入 dev/jwt_token.txt（长度 $($token.Length)）"
