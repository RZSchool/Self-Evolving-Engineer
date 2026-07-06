$ErrorActionPreference = "Stop"

& python (Join-Path $PSScriptRoot "scripts\uninstall_see_command.py") (Join-Path $PSScriptRoot "see.py") @args
exit $LASTEXITCODE
