param([switch]$Pause)
$ErrorActionPreference = 'SilentlyContinue'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

function Find-Remap {
    $procs = Get-CimInstance Win32_Process | Where-Object {
        $_.Name -eq 'remap.exe' -or (($_.Name -eq 'pythonw.exe' -or $_.Name -eq 'python.exe') -and $_.CommandLine -like '*remap.py*')
    }
    return @($procs | ForEach-Object { $_.ProcessId })
}

function Invoke-Elevated {
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    if ($Pause) { $argList += '-Pause' }
    try {
        Start-Process powershell -Verb RunAs -ArgumentList $argList
        Write-Host "已请求管理员权限，请在弹出的窗口点「是」完成停止。"
        exit 0
    } catch {
        Write-Host "已取消提权，没有执行停止。"
        exit 3
    }
}

function Complete-Stop {
    if ($Pause) {
        New-Item -Path (Join-Path $PSScriptRoot 'paused.flag') -ItemType File -Force | Out-Null
        Write-Host "已暂停：本次停止，并且下次开机不会自动启动。"
    } else {
        Write-Host "已停止：按键恢复原样。"
    }
}

$targets = @(Find-Remap)

$mutexExists = $false
try {
    $m = [System.Threading.Mutex]::OpenExisting('Local\KeyboardFnRemap')
    $m.Dispose()
    $mutexExists = $true
} catch [System.Threading.WaitHandleCannotBeOpenedException] {
    $mutexExists = $false
} catch {
    $mutexExists = $true
}

if ($targets.Count -eq 0 -and $mutexExists -and -not $isAdmin) {
    Write-Host "检测到工具在运行（可能是管理员权限），需要提权才能停止..."
    Invoke-Elevated
}

if ($targets.Count -eq 0) {
    if ($mutexExists) {
        Write-Host "检测到工具在运行，但当前权限看不到它的进程。请右键本文件，以管理员身份运行。"
    } else {
        Write-Host "当前没有在运行。"
        Complete-Stop
    }
    exit
}

foreach ($t in $targets) { taskkill /PID $t /F | Out-Null }
Start-Sleep -Milliseconds 800

$alive = @()
foreach ($t in $targets) {
    if (Get-Process -Id $t -ErrorAction SilentlyContinue) { $alive += $t }
}

if ($alive.Count -gt 0) {
    if (-not $isAdmin) {
        Write-Host "停止失败，需要提权..."
        Invoke-Elevated
    }
    Write-Host ("无法停止进程：{0}" -f ($alive -join ','))
    exit 1
}

Complete-Stop
