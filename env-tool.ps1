param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$PassThruArgs
)
python (Join-Path $PSScriptRoot "run_cli.py") @PassThruArgs
