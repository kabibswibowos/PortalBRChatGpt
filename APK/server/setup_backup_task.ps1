$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'backup_appwrite.py'
$taskName = 'Belgindo Attend Appwrite Backup'
$action = New-ScheduledTaskAction -Execute 'py.exe' -Argument "-3 `"$scriptPath`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -Daily -At '02:00'
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Description 'Encrypted daily backup of Belgindo Attend Appwrite TablesDB and Storage.' -Force | Out-Null
Write-Host "Task '$taskName' dibuat untuk berjalan setiap hari pukul 02:00 saat akun Windows ini sedang login."
