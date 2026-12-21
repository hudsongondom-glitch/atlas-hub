# The one command for the bot. Run .\bot.ps1 to see what it can do.
param(
    [Parameter(Position = 0)][string]$Command = "help",
    [string]$From,          # new only: create the client from a filled-in intake form
    [switch]$Blank,         # new only: copy the empty template instead of asking questions
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Name
)

$help = @"
Usage:  .\bot.ps1 <command>

  list             Show all clients and which one is active
  new <name>       Create a new client by answering a few questions
                   -From <form.txt>  use a filled-in intake form instead (blank form: ..\docs\intake-form.txt)
                   -Blank            copy the empty template and fill it in by hand
  import <name> <files or web addresses>
                   Turn the business's documents (PDF, Word, text, web page) into FAQ questions.
                   Shows them first and asks before adding them to faq.md. Uses the AI model: costs a little.
  use <name>       Switch to a client
  check [name]     Look for mistakes in a client (the active one if you give no name)
  test             Run the active client's tests
  chat             Open the chat screen for the active client
  whatsapp         Start WhatsApp for the active client
  site             Open the demo website at http://localhost:8080 (sign up, set up a business, connectors)
"@

$commands = "list", "new", "import", "use", "check", "test", "chat", "whatsapp", "site"
if ($Command -eq "help") { Write-Host $help; exit 0 }
if ($Command -notin $commands) {
    Write-Host "There is no command called '$Command'.`n"
    Write-Host $help
    exit 1
}

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "The bot is not installed yet. Run these two lines in $PSScriptRoot, then try again:"
    Write-Host "  python -m venv .venv"
    Write-Host "  .\.venv\Scripts\python -m pip install -r requirements.txt"
    exit 1
}

# Show Polish and Shona text correctly, then put the window's setting back
$oldEncoding = [Console]::OutputEncoding
try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    $extra = @()
    if ($From) { $extra += "--from", $From }
    if ($Blank) { $extra += "--blank" }
    & $python (Join-Path $PSScriptRoot "src\manage.py") $Command.ToLower() @Name @extra
    $code = $LASTEXITCODE
}
finally {
    [Console]::OutputEncoding = $oldEncoding
}
exit $code
