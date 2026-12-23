# Looks only: will Windows ask at the PC before an installer runs? Writes Saved\tools_uac.txt.
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$(
  Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' | Format-List EnableLUA, ConsentPromptBehaviorAdmin, PromptOnSecureDesktop
  whoami /groups | Select-String 'S-1-16|S-1-5-32-544'
) 2>&1 | Out-String -Width 200 | Set-Content -Encoding UTF8 (Join-Path $Root 'Saved\tools_uac.txt')
'written'
