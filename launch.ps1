$ErrorActionPreference = 'Stop'

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    try {
        Start-Process powershell -Verb RunAs -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    } catch {
        Write-Host "已取消提权，未启动。"
    }
    exit
}

$root = $PSScriptRoot
$exe = Join-Path $root 'remap.exe'
$taskName = 'KeyboardFnRemap'

if (-not (Test-Path -LiteralPath $exe)) {
    Write-Host "找不到 remap.exe，请确认所有文件都解压到了同一个目录。"
    Start-Sleep -Seconds 3
    exit 1
}

# 重启语义：先停掉旧实例
$procs = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq 'remap.exe' -or (($_.Name -eq 'pythonw.exe' -or $_.Name -eq 'python.exe') -and $_.CommandLine -like '*remap.py*')
}
if ($procs) {
    foreach ($p in $procs) { taskkill /PID $p.ProcessId /F | Out-Null }
    Start-Sleep -Milliseconds 800
}

# 清除暂停标记（从暂停状态恢复）
Remove-Item -LiteralPath (Join-Path $root 'paused.flag') -Force -ErrorAction SilentlyContinue

# 注册或修复计划任务（-Force 每次重写路径，移动文件夹后重跑即可修正）
$action = New-ScheduledTaskAction -Execute $exe -Argument '--autostart'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -RunLevel Highest -LogonType Interactive
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null

# 任务若被暂停/禁用则恢复
Enable-ScheduledTask -TaskName $taskName | Out-Null

# 立即启动
Start-Process -FilePath $exe -WorkingDirectory $root

Write-Host "已启动，并已设置开机自启（计划任务：$taskName）。"
Write-Host "暂停请双击 暂停.bat；彻底删除请双击 卸载.bat。"
Start-Sleep -Seconds 2
