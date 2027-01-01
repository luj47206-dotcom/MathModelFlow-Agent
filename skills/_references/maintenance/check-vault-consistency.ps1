param(
    [string]$VaultRoot = $env:VAULT_ROOT,
    [string]$ReferenceRoot = (Join-Path $PSScriptRoot '..\selection'),
    [string]$AnalysisSkill = (Join-Path $PSScriptRoot '..\..\02contest-analysis\SKILL.md')
)

if ([string]::IsNullOrWhiteSpace($VaultRoot)) {
    Write-Output 'SKIP: VAULT_ROOT is unset'
    return
}
if ($VaultRoot -ceq '@bundled') { $VaultRoot = Join-Path $PSScriptRoot '..\vault\knowledge' }
if (-not (Test-Path -LiteralPath $VaultRoot -PathType Container)) { throw 'Invalid VaultRoot' }
if (Test-Path -LiteralPath (Join-Path $VaultRoot '00-总导航\组件索引.tsv') -PathType Leaf) {
    & python -B (Join-Path $PSScriptRoot '..\vault\vault_search.py') --root $VaultRoot --check
    if ($LASTEXITCODE -ne 0) { throw 'Vault index check failed' }
    return
}

$failures = [System.Collections.Generic.List[string]]::new()

function Test-RequiredPath {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        $failures.Add("Missing: $Path")
    }
}

$typeRoot = Get-ChildItem -Directory -LiteralPath $VaultRoot | Where-Object { $_.Name -like '20-*' } | Select-Object -First 1
$methodRoot = Get-ChildItem -Directory -LiteralPath $VaultRoot | Where-Object { $_.Name -like '30-*' } | Select-Object -First 1
$componentRoot = Get-ChildItem -Directory -LiteralPath $VaultRoot | Where-Object { $_.Name -like '40-*' } | Select-Object -First 1
if ($null -eq $typeRoot) { $failures.Add('Missing type-card directory (20-*).') }
if ($null -eq $methodRoot) { $failures.Add('Missing method-card directory (30-*).') }
if ($null -eq $componentRoot) { $failures.Add('Missing component directory (40-*).') }

if ($null -ne $componentRoot) {
    foreach ($prefix in 41..48) {
        if (-not (Get-ChildItem -Directory -LiteralPath $componentRoot.FullName | Where-Object { $_.Name -like "$prefix-*" })) {
            $failures.Add("Missing component subdirectory: $prefix-*")
        }
    }
}

if ($null -ne $typeRoot -and (Get-ChildItem -File -LiteralPath $typeRoot.FullName -Filter '*.md').Count -lt 11) {
    $failures.Add('Type-card directory has fewer than 10 cards plus README.')
}

$methodMap = Get-Content -Raw -Encoding utf8 (Join-Path $ReferenceRoot 'method-map.md')
if ($methodMap -notmatch 'Vault' -or $methodMap -notmatch 'Coverage') {
    $failures.Add('method-map.md lacks Vault coverage columns.')
}

$combatSheet = Get-Content -Raw -Encoding utf8 (Join-Path $ReferenceRoot 'combat-sheet-template.md')
$analysis = Get-Content -Raw -Encoding utf8 $AnalysisSkill
if ($combatSheet -notmatch '\| 16 \|') {
    $failures.Add('combat-sheet-template.md is not the 16-field version.')
}
if ($analysis -notmatch '### 16 ') {
    $failures.Add('02contest-analysis does not use the 16-field template.')
}

if ($failures.Count -gt 0) {
    $failures | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Host 'Vault and workflow references are consistent.'
