# Installs Microsoft's Visual Studio 2022 Build Tools (the C++ compiler Unreal 5.6 asks for) from Microsoft, through winget.
# Danny said yes to the download, the install and Microsoft's licence terms on 23 December 2026. Windows itself asks for a
# Yes at the PC once. Writes Saved\tools_install.txt. Removing it again: Settings > Apps > Visual Studio Build Tools 2022.
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$log = Join-Path $Root 'Saved\tools_install.txt'
$parts = 'Microsoft.VisualStudio.Workload.VCTools', 'Microsoft.VisualStudio.Component.VC.14.38.17.8.x86.x64', 'Microsoft.VisualStudio.Component.Windows11SDK.22621',
  'Microsoft.Net.Component.4.8.SDK', 'Microsoft.Net.Component.4.6.2.TargetingPack'
$override = '--passive --wait --norestart ' + (($parts | ForEach-Object { "--add $_" }) -join ' ')
"$(Get-Date) begin: $override" | Set-Content -Encoding UTF8 $log
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact --source winget --disable-interactivity --accept-package-agreements --accept-source-agreements --override $override 2>&1 | Out-String | Add-Content -Encoding UTF8 $log
"$(Get-Date) winget ended with $LASTEXITCODE" | Add-Content -Encoding UTF8 $log
$vw = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (Test-Path $vw) { & $vw -all -products * -property installationPath | Add-Content -Encoding UTF8 $log }
Get-ChildItem 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Tools\MSVC' -ErrorAction SilentlyContinue | ForEach-Object Name | Add-Content -Encoding UTF8 $log
Get-Content $log -Tail 12
