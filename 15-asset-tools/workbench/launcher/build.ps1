# Build the Windows launcher using the .NET SDK and Windows .NET Framework.
[CmdletBinding()]
param([string] $OutputDirectory = (Join-Path $PSScriptRoot '..\..\..'))
$ErrorActionPreference = 'Stop'
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319'
$sdk = dotnet --list-sdks | Select-Object -Last 1
if ($sdk -notmatch '^(\S+)\s+\[(.+)\]') { throw 'A .NET SDK is required to rebuild the launcher.' }
$csc = Join-Path $Matches[2] "$($Matches[1])\Roslyn\bincore\csc.dll"
$exe = Join-Path (Resolve-Path -LiteralPath $OutputDirectory).Path 'TongSIM 资产工作台.exe'
$icon = Join-Path $PSScriptRoot '..\brand.ico'
$src = Join-Path $PSScriptRoot 'Launcher.cs'
$refs = @('mscorlib', 'System', 'System.Core', 'System.Windows.Forms') | ForEach-Object { "/reference:$framework\$_.dll" }
dotnet $csc /nologo /nostdlib+ /deterministic+ /optimize+ /target:winexe /platform:anycpu /codepage:65001 $refs "/win32icon:$icon" "/out:$exe" $src
if ($LASTEXITCODE -ne 0) { throw 'Launcher compilation failed.' }
Get-FileHash -LiteralPath $exe
