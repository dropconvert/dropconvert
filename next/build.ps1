# Builds DropConvert into next\out (needs: pip install pyinstaller; build.ps1 -py PYTHON -out FOLDER for others):
#   app\dropconvert\     the app as a folder (what the setup installs: opens at once)
#   dist\dropconvert.exe         one file, nothing to install
#   dist\dropconvert-setup.exe   installs the folder (it carries the app's own exe as app.bin)
param([string]$py = "", [string]$out = "")
$r = Split-Path $PSScriptRoot; if (!$py) { $py = if (Test-Path "$r\work\py314\python.exe") { "$r\work\py314\python.exe" } else { "python" } }
$ff = if (Test-Path "$r\next\ffmpeg\ffmpeg.exe") { "--add-data ""$r\next\ffmpeg\ffmpeg.exe;.""" } else { "" }
$o = if ($out) { $out } else { "$r\next\out" }; New-Item -ItemType Directory -Force $o | Out-Null; Set-Location $o
$x = "numpy matplotlib sv_ttk pywinstyles darkdetect lxml setuptools pkg_resources distutils pydoc_data packaging win32ui pythonwin win32uiole dde".Split(" ") | ForEach-Object { "--exclude-module $_" }
function Build-One($kind, $name, $dist, $more) {
  cmd /c "$py -m PyInstaller --noconfirm --$kind --windowed --name $name --icon $r\dropconvert.ico --distpath $dist --workpath $o\work_$name$kind --specpath $o\work_$name$kind --paths $r --paths $r\next --additional-hooks-dir $r\next\hooks --hidden-import dropconvert --hidden-import model --hidden-import docs --hidden-import shell --hidden-import win32com.shell.shell --collect-all pillow_heif --add-data ""$r\fonts;fonts"" --add-data ""$r\languages.txt;."" --add-data ""$r\next\ui;ui"" --add-data ""$r\dropconvert.ico;."" --add-data ""$r\LICENSE;licenses"" --add-data ""$r\THIRD-PARTY-LICENSES.txt;licenses"" $ff $more $($x -join ' ') --version-file $r\version.txt $r\next\main.py > $o\build_$name$kind.log 2>&1"
  "$name $kind exit $LASTEXITCODE"
}
$env:PYINSTALLER_CONFIG_DIR = "$o\cache"
Build-One "onedir" "dropconvert" "$o\app" ""
Copy-Item "$o\app\dropconvert\dropconvert.exe" "$o\app.bin" -Force
Build-One "onefile" "dropconvert" "$o\dist" ""
Build-One "onefile" "dropconvert-setup" "$o\dist" "--add-data ""$o\app.bin;."""
Get-ChildItem "$o\dist" | Select-Object Name, Length | Out-String
