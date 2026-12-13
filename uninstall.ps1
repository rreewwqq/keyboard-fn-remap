$ErrorActionPreference = 'SilentlyContinue'
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    try {
        Start-Process powershell -Verb RunAs -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $PSCommandPath + '"'))
    } catch {
        Write-Host "已取消提权，没有卸载。"
    }
    exit
}

$procs = Get-CimInstance Win32_Process | Where-Object {
    $_.Name -eq 'remap.exe' -or (($_.Name -eq 'pythonw.exe' -or $_.Name -eq 'python.exe') -and $_.CommandLine -like '*remap.py*')
}
if ($procs) {
    foreach ($p in $procs) { Stop-Process -Id $p.ProcessId -Force }
    Write-Host "已停止运行中的程序。"
}

$taskName = 'KeyboardFnRemap'
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "已删除计划任务：$taskName"
} else {
    Write-Host "没有找到计划任务（可能本来就没装）。"
}

$path = $PSScriptRoot
Write-Host "2 秒后删除文件夹：$path"
Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -ArgumentList @('-NoProfile', '-Command', "Start-Sleep -Seconds 2; Remove-Item -LiteralPath '$path' -Recurse -Force")
