# Looks, changes nothing: which compiler this copy of Unreal wants, and what is already here. Writes Saved\tools_check.txt.
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $Root 'Saved\tools_check.txt'
$(
  Get-Date
  'winget ' + (winget --version)
  Get-Content 'C:\Program Files\Epic Games\UE_5.6\Engine\Config\Windows\Windows_SDK.json'
  $vw = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
  if (Test-Path $vw) { & $vw -all -products * -format json } else { 'no vswhere' }
  Get-ChildItem 'C:\Program Files (x86)\Windows Kits\10\Include' -ErrorAction SilentlyContinue | ForEach-Object Name
  Get-ChildItem 'C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework' -ErrorAction SilentlyContinue | ForEach-Object Name
  Get-PSDrive C | Format-List Used, Free
  winget show --id Microsoft.VisualStudio.2022.BuildTools --exact --source winget --disable-interactivity --accept-source-agreements
) 2>&1 | Out-String -Width 220 | Set-Content -Encoding UTF8 $out
'written ' + $out
