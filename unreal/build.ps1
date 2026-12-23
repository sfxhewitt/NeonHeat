<#
  Builds and tests the Unreal version of SLOWBURN with nothing on screen.

    powershell -ExecutionPolicy Bypass -File build.ps1                 everything: compile, content, self-played test
    powershell -ExecutionPolicy Bypass -File build.ps1 -Steps check    only look at what is installed; changes nothing
    powershell -ExecutionPolicy Bypass -File build.ps1 -Steps compile,content,test,package

  Every step writes a log to Saved\Build and the state of play to Saved\Build\status.json, so progress can be read from elsewhere.
  Steps that work the graphics card wait until nobody has touched the PC for 15 minutes. -Now skips that wait.

    powershell -ExecutionPolicy Bypass -File build.ps1 -Watch          build again each time Saved\Build\next.json is replaced

  Watch mode runs only the steps below, by name, for this project. It ends by itself after 12 hours, when the PC restarts, or as
  soon as a file called stop.txt appears in this folder.
#>
param(
  [string[]]$Steps = @('check', 'unpack', 'compile', 'content', 'test'),
  [string]$Engine = '',
  [string]$ContentSteps = '',
  [int]$IdleMinutes = 15,
  [int]$Width = 2560,
  [int]$Height = 1440,
  [switch]$Now,
  [switch]$Watch
)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Project = Join-Path $Root 'Slowburn.uproject'
$Logs = Join-Path $Root 'Saved\Build'
New-Item -ItemType Directory -Force $Logs | Out-Null
$Steps = $Steps | ForEach-Object { $_ -split ',' } | Where-Object { $_ }
$State = [ordered]@{ started = (Get-Date).ToString('s'); step = ''; done = @(); failed = ''; note = ''; facts = [ordered]@{} }
function Save-State { $State.updated = (Get-Date).ToString('s'); $State | ConvertTo-Json -Depth 5 | Set-Content -Encoding UTF8 (Join-Path $Logs 'status.json') }

Add-Type 'using System;using System.Runtime.InteropServices;public class SbIdle{[StructLayout(LayoutKind.Sequential)]struct L{public uint s;public uint t;}[DllImport("user32.dll")]static extern bool GetLastInputInfo(ref L l);public static uint Ms(){L l=new L();l.s=8;GetLastInputInfo(ref l);return (uint)Environment.TickCount-l.t;}}'
function Get-Idle { [math]::Round([SbIdle]::Ms() / 60000, 1) }
function Wait-Idle {
  if ($Now) { return }
  while ((Get-Idle) -lt $IdleMinutes) {
    $State.note = "waiting: PC last touched $(Get-Idle) minutes ago"; Save-State
    Start-Sleep -Seconds 60
  }
  $State.note = ''; Save-State
}

function Find-Engine {
  if ($Engine) { return $Engine }
  $seen = @()
  foreach ($k in 'HKLM:\SOFTWARE\EpicGames\Unreal Engine\*') {
    Get-ItemProperty $k -ErrorAction SilentlyContinue | ForEach-Object { if ($_.InstalledDirectory) { $seen += $_.InstalledDirectory } }
  }
  $seen += Get-ChildItem 'C:\Program Files\Epic Games' -Directory -Filter 'UE_5*' -ErrorAction SilentlyContinue | ForEach-Object FullName
  $seen | Where-Object { Test-Path (Join-Path $_ 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') } | Sort-Object { [version](($_ -replace '.*UE_', '') -replace '[^0-9.]', '') } -Descending | Select-Object -First 1
}

# Runs a program with no window, below everything else on the PC, and keeps its whole output.
function Invoke-Quiet([string]$Name, [string]$Exe, [string[]]$Arguments, [int[]]$Good = @(0)) {
  $log = Join-Path $Logs "$Name.log"
  $p = Start-Process -FilePath $Exe -ArgumentList $Arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput $log -RedirectStandardError "$log.err"
  $null = $p.Handle
  try { $p.PriorityClass = 'BelowNormal' } catch {}
  $p.WaitForExit()
  if ($Good -notcontains $p.ExitCode) {
    $tail = (Select-String -Path $log -Pattern 'error', 'fatal' -SimpleMatch | Select-Object -Last 12 | ForEach-Object Line) -join "`n"
    throw "$Name stopped with code $($p.ExitCode).`n$tail"
  }
}

function Step-check {
  $ue = Find-Engine
  $State.facts.engine = "$ue"
  if ($ue) {
    $v = Get-Content (Join-Path $ue 'Engine\Build\Build.version') -Raw | ConvertFrom-Json
    $State.facts.engineVersion = "$($v.MajorVersion).$($v.MinorVersion).$($v.PatchVersion)"
  }
  $vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
  $State.facts.compiler = if (Test-Path $vswhere) { "$(& $vswhere -products * -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationVersion)" } else { '' }
  $State.facts.windowsSdk = (Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\Include" -Directory -ErrorAction SilentlyContinue | ForEach-Object Name) -join ', '
  $State.facts.freeGB = [math]::Round((Get-PSDrive C).Free / 1GB)
  $State.facts.gpu = (Get-CimInstance Win32_VideoController | ForEach-Object Name) -join ', '
  $State.facts.idleMinutes = Get-Idle
  $State.facts.netFx = "$((Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction SilentlyContinue).Release)"
  Save-State
  if (-not $ue) { throw 'No Unreal Engine 5 found.' }
}
function Step-unpack {
  # Source.zip is the code; Import.zip.00, .01 ... are the models, textures and sounds, cut up to fit through the door.
  $mark = Join-Path $Logs 'unpacked.json'
  $had = if (Test-Path $mark) { Get-Content $mark -Raw | ConvertFrom-Json } else { $null }
  $now = [ordered]@{ source = ''; import = '' }
  $src = Join-Path $Root 'Source.zip'
  if (Test-Path $src) {
    $now.source = (Get-FileHash $src).Hash
    if (-not $had -or $had.source -ne $now.source) { Expand-Archive -Path $src -DestinationPath $Root -Force }
  }
  $parts = Get-ChildItem $Root -Filter 'Import.zip.*' -ErrorAction SilentlyContinue | Sort-Object Name
  if ($parts) {
    $now.import = (($parts | Get-FileHash).Hash) -join ''
    if (-not $had -or $had.import -ne $now.import) {
      $zip = Join-Path $Logs 'Import.zip'
      $out = [IO.File]::Create($zip)
      foreach ($p in $parts) { $in = [IO.File]::OpenRead($p.FullName); $in.CopyTo($out); $in.Close() }
      $out.Close()
      if (Test-Path (Join-Path $Root 'Import')) { Remove-Item (Join-Path $Root 'Import') -Recurse -Force }
      Expand-Archive -Path $zip -DestinationPath $Root -Force
      Remove-Item $zip
    }
  }
  $now | ConvertTo-Json | Set-Content -Encoding UTF8 $mark
}
function Step-compile {
  if (-not $State.facts.compiler) { Step-check }
  if (-not $State.facts.compiler) { throw 'The Microsoft C++ compiler is not installed (Visual Studio Build Tools, C++ workload).' }
  $ue = Find-Engine
  $mm = $State.facts.engineVersion -replace '\.\d+$', ''
  $json = Get-Content $Project -Raw
  $fixed = $json -replace '"EngineAssociation":\s*"[^"]*"', "`"EngineAssociation`": `"$mm`""
  if ($fixed -ne $json) { Set-Content -Path $Project -Value $fixed -Encoding UTF8 -NoNewline }
  Invoke-Quiet 'compile' (Join-Path $ue 'Engine\Build\BatchFiles\Build.bat') @('SlowburnEditor', 'Win64', 'Development', "-Project=`"$Project`"", '-WaitMutex', '-NoHotReloadFromIDE')
}
function Step-content {
  Wait-Idle
  $ue = Find-Engine
  if ($ContentSteps) { $env:SB_STEPS = $ContentSteps } else { Remove-Item Env:SB_STEPS -ErrorAction SilentlyContinue }
  Invoke-Quiet 'content' (Join-Path $ue 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') @("`"$Project`"", '-run=pythonscript', "-script=`"$($Root -replace '\\', '/')/Scripts/build_content.py`"", '-unattended', '-nosplash', '-nop4', '-stdout', '-FullStdOutLogOutput') @(0, 1)
  if (-not (Test-Path (Join-Path $Root 'Content\Maps\LanternRow.umap'))) { throw 'The content step made no map: see content.log.' }
}
function Step-test {
  Wait-Idle
  $ue = Find-Engine
  $shots = Join-Path $Root 'Shots'
  if (Test-Path $shots) { Remove-Item $shots -Recurse -Force }
  Invoke-Quiet 'test' (Join-Path $ue 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') @("`"$Project`"", '/Game/Maps/LanternRow', '-game', '-SbShots', '-RenderOffscreen', "-ResX=$Width", "-ResY=$Height", '-ForceRes', '-unattended', '-nosplash', '-nosound', '-stdout', '-FullStdOutLogOutput') @(0, 1)
  if (-not (Test-Path (Join-Path $shots 'report.txt'))) { throw 'The test run did not finish: see test.log.' }
  $State.facts.test = (Get-Content (Join-Path $shots 'report.txt') -TotalCount 2) -join '; '
}
function Step-package {
  $ue = Find-Engine
  Invoke-Quiet 'package' (Join-Path $ue 'Engine\Build\BatchFiles\RunUAT.bat') @('BuildCookRun', "-project=`"$Project`"", '-noP4', '-platform=Win64', '-clientconfig=Development', '-cook', '-build', '-stage', '-pak', '-iostore', '-archive', "-archivedirectory=`"$(Join-Path $Root 'Build')`"", '-unattended', '-utf8output')
}

$Allowed = 'check', 'unpack', 'compile', 'content', 'test', 'package'
function Invoke-Steps([string[]]$List) {
  $State.started = (Get-Date).ToString('s'); $State.done = @(); $State.failed = ''; $State.note = ''
  try {
    foreach ($s in $List) {
      if ($Allowed -notcontains $s) { throw "There is no step called '$s'." }
      $State.step = $s; Save-State
      & "Step-$s"
      $State.done += $s; Save-State
    }
    $State.step = 'finished'
  } catch {
    $State.failed = "$($State.step): $($_.Exception.Message)"
  }
  Save-State
}

if (-not $Watch) {
  Invoke-Steps $Steps
  Get-Content (Join-Path $Logs 'status.json')
  if ($State.failed) { exit 1 }
  exit 0
}
$next = Join-Path $Logs 'next.json'
$stop = Join-Path $Root 'stop.txt'
$until = (Get-Date).AddHours(12)
$last = ''
$State.note = 'watching'; Save-State
while ((Get-Date) -lt $until -and -not (Test-Path $stop)) {
  if (Test-Path $next) {
    $stamp = (Get-Item $next).LastWriteTimeUtc.Ticks
    if ("$stamp" -ne $last) {
      $last = "$stamp"
      Start-Sleep -Seconds 2
      try {
        $job = Get-Content $next -Raw | ConvertFrom-Json
        $ContentSteps = "$($job.content)"
        Invoke-Steps @($job.steps)
      } catch { $State.failed = "next.json: $($_.Exception.Message)" }
      $State.facts.idleMinutes = Get-Idle
      $State.note = 'watching'; Save-State
    }
  }
  Start-Sleep -Seconds 5
}
$State.step = 'stopped watching'; $State.note = ''; Save-State
