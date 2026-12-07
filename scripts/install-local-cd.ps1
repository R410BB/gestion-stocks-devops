param([switch]$Stop)
$ErrorActionPreference = 'Stop'
$taskName = 'StockPilot-Local-CD'
$workspace = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$installed = Join-Path $workspace '.local\cd-agent\installed\runner.py'
$pythonCommand = (Get-Command python.exe -ErrorAction Stop).Source
$pythonWindowless = Join-Path (Split-Path -Parent $pythonCommand) 'pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonWindowless)) { throw 'pythonw.exe est requis pour un agent sans fenetre.' }
$existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($existing) {
    if ($existing.Actions.Count -ne 1 -or $existing.Actions[0].Execute -ne $pythonWindowless -or -not $existing.Actions[0].Arguments.Contains($installed)) {
        throw 'Une autre tache porte ce nom ; aucune modification effectuee.'
    }
    Stop-ScheduledTask -TaskName $taskName
}
if ($Stop) { Write-Output 'Agent arrete. Les services et volumes sont conserves.'; exit 0 }
& $pythonCommand (Join-Path $PSScriptRoot 'local_cd.py') install
if ($LASTEXITCODE -ne 0) { throw 'Installation du controleur refusee.' }
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute $pythonWindowless -Argument ('"' + $installed + '" watch --interval 30') -WorkingDirectory $workspace
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity
$principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
$definition = New-ScheduledTask -Action $action -Trigger $trigger -Principal $principal -Settings $settings
Register-ScheduledTask -TaskName $taskName -InputObject $definition -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Output 'Agent CD local actif (session utilisateur, sans elevation, interrogation toutes les 30 secondes).'
