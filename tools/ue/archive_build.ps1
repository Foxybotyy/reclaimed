# Copies the staged Shipping build (Saved\StagedBuilds\Windows) over the player's copy in Documents\Reclaimed Game\Windows.
# Used when the game was running during packaging (its paks are locked). Close every Reclaimed window first.
$src = "C:\Users\badfo\Documents\Unreal Projects\Reclaimed\Saved\StagedBuilds\Windows"
$dst = "C:\Users\badfo\Documents\Reclaimed Game\Windows"
if (Get-Process Reclaimed-Win64-Shipping -ErrorAction SilentlyContinue) { "Reclaimed is still running - close it first"; exit 1 }
robocopy $src $dst /E /NFL /NDL /NJH /NP | Out-Null
"copied"
