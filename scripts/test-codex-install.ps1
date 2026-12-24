# Exercise the checked-out PR with a clean user profile and no account credentials.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$env:CODEX_HOME = Join-Path $env:RUNNER_TEMP 'codex installation'
New-Item -ItemType Directory -Path $env:CODEX_HOME | Out-Null
codex plugin marketplace add (Get-Location).Path
$plugin = codex plugin add lingmind@lingmind-annex --json | ConvertFrom-Json
if ($plugin.pluginId -ne 'lingmind@lingmind-annex' -or $plugin.authPolicy -ne 'ON_INSTALL') {
    throw 'Incorrect plugin identity or login policy'
}
$installed = $plugin.installedPath
if (Test-Path (Join-Path $installed '.app.json')) { throw 'Unexpected private App dependency' }
$source = Get-ChildItem plugins/lingmind/skills -Filter SKILL.md -Recurse
$skills = Get-ChildItem (Join-Path $installed 'skills') -Filter SKILL.md -Recurse
if ($skills.Count -lt 14 -or (Compare-Object $source.Directory.Name $skills.Directory.Name)) {
    throw 'Incomplete skill set'
}
$servers = @(codex mcp list --json | ConvertFrom-Json | Where-Object name -eq 'lingmind')
if ($servers.Count -ne 1 -or !$servers[0].enabled -or $servers[0].transport.url -ne 'https://connect.lingmind.cn/mcp') {
    throw 'Codex did not load LingMind Connect'
}
Write-Output "Installed $($plugin.version) with $($skills.Count) skills and LingMind Connect"
