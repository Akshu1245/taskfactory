# Native Windows (PowerShell) launcher. Recommended path is WSL2 (see WINDOWS.md).
#   powershell -ExecutionPolicy Bypass -File scripts\run_factory.ps1 --workdir .run --implementer claude --tester codex
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$py = if (Get-Command py -ErrorAction SilentlyContinue) { @("py", "-3") } else { @("python") }
& $py[0] $py[1..9] -c "import sys; sys.exit(sys.version_info < (3, 11))"
if ($LASTEXITCODE -ne 0) { [Console]::Error.WriteLine("Python 3.11+ required"); exit 2 }  # Write-Error would throw (exit 1)
& $py[0] $py[1..9] -m tf.run_factory @args
exit $LASTEXITCODE
