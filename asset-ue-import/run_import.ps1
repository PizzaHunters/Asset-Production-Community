[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Manifest,
    [string]$Source,
    [ValidateSet('preflight','apply','verify')][string]$Mode = 'preflight',
    [string]$Project = 'D:\TongSim\trunk\TongTestUE5.uproject',
    [string]$Editor = 'D:\TongSimUnrealEngine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
)
$ErrorActionPreference = 'Stop'
$Project = (Resolve-Path -LiteralPath $Project).Path
$Editor = (Resolve-Path -LiteralPath $Editor).Path
if ([IO.Path]::GetFileName($Project) -ne 'TongTestUE5.uproject') { throw 'Expected TongSIM / TongTestUE5.uproject' }
$Manifest = (Resolve-Path -LiteralPath $Manifest).Path
if ($Mode -ne 'verify') {
    if (!$Source) { throw 'Specify -Source for preflight and apply.' }
    $Source = (Resolve-Path -LiteralPath $Source).Path
}
$ScriptPath = Join-Path $PSScriptRoot 'scripts\tongsim_import.py'
$Saved = @($env:TONGSIM_MANIFEST,$env:TONGSIM_SOURCE,$env:TONGSIM_IMPORT_MODE)
try {
    $env:TONGSIM_MANIFEST = $Manifest
    $env:TONGSIM_SOURCE = $Source
    $env:TONGSIM_IMPORT_MODE = $Mode
    $Log = Join-Path ([IO.Path]::GetTempPath()) ("TongSIM-import-" + [guid]::NewGuid().ToString('N') + ".log")
    $Params = @(('"' + $Project + '"'), '-run=pythonscript', ('-script="' + $ScriptPath + '"'),
        '-EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities',
        '-ini:Engine:[ConsoleVariables]:Interchange.FeatureFlags.Import.FBX=False',
        '-unattended','-NullRHI','-NoSound','-NoSplash','-NoP4','-NoAssetRegistryCache',
        '-NoShaderCompile','-NoAnalytics',('-abslog="' + $Log + '"'))
    $Process = Start-Process -FilePath $Editor -ArgumentList $Params -PassThru -WindowStyle Hidden -Wait
    $Result = Select-String -LiteralPath $Log -SimpleMatch 'TONGSIM_MATERIAL_RESULT ' -Encoding UTF8
    if ($Process.ExitCode -ne 0 -or !$Result) { throw "Check UE log: $Log" }
    Write-Verbose "UE log: $Log"
    ($Result | Select-Object -Last 1).Line -replace '^.*?TONGSIM_MATERIAL_RESULT ', ''
} finally {
    $env:TONGSIM_MANIFEST = $Saved[0]
    $env:TONGSIM_SOURCE = $Saved[1]
    $env:TONGSIM_IMPORT_MODE = $Saved[2]
}
