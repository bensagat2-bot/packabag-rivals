$ErrorActionPreference = "Stop"
python "$PSScriptRoot\patch_rivals.py"
python "$PSScriptRoot\bundle_all.py"
python "$PSScriptRoot\make_allinone.py"
