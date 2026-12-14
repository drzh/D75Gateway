# Run on 64-bit Windows with Python 3.12 installed, or in the GitHub Actions job.
# Build-time dependencies are NOT required on end-user machines.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
function Invoke-CheckedPython {
    & python @args
    if ($LASTEXITCODE -ne 0) { throw "Python command failed: $args" }
}
Invoke-CheckedPython -c "import os,struct; assert os.name == 'nt' and struct.calcsize('P') == 8"
Invoke-CheckedPython -m pip install 'pyinstaller==6.22.3' 'pystray==0.19.5' 'Pillow==11.3.0'
Invoke-CheckedPython -m scripts.windows_branding
# The primary application uses the Windows GUI subsystem, not a hidden console.
Invoke-CheckedPython -m PyInstaller --noconfirm --clean --onefile --windowed --icon build/branding/radio.ico --version-file build/branding/version.txt --hidden-import pystray._win32 --name D75Gateway --add-data 'd75gateway/web/assets;d75gateway/web/assets' --add-data 'd75gateway/resources/defaults;d75gateway/resources/defaults' d75_windows_gui.py
Invoke-CheckedPython -m PyInstaller --noconfirm --clean --onefile --console --icon build/branding/radio.ico --version-file build/branding/version.txt --hidden-import pystray._win32 --name D75Gateway-CLI --add-data 'd75gateway/web/assets;d75gateway/web/assets' --add-data 'd75gateway/resources/defaults;d75gateway/resources/defaults' d75_windows.py
$gui = Join-Path $PWD 'dist\D75Gateway.exe'
$exe = Join-Path $PWD 'dist\D75Gateway-CLI.exe'
# Assert the PE subsystem and wait explicitly for the windowed smoke test.
Invoke-CheckedPython scripts/check_windows_subsystem.py $gui $exe
$smoke = Start-Process -FilePath $gui -ArgumentList '--gui-check' -PassThru -Wait
if ($smoke.ExitCode -ne 0) { throw 'Windowed GUI smoke test failed' }
& $exe --version
if ($LASTEXITCODE -ne 0) { throw 'Executable version smoke test failed' }
& $exe --help
if ($LASTEXITCODE -ne 0) { throw 'Executable CLI smoke test failed' }
& $exe --gui-check
if ($LASTEXITCODE -ne 0) { throw 'Executable GUI dependency smoke test failed' }
# Test the real frozen entry points and authenticated HTTP server, not just imports.
& $exe --demo --help
if ($LASTEXITCODE -ne 0) { throw 'Executable Demo argument parser failed' }
& $exe --demo --demo-check
if ($LASTEXITCODE -ne 0) { throw 'Executable Demo HTTP test failed' }
$smoke = Start-Process -FilePath $gui -ArgumentList @('--demo','--demo-check') -PassThru
if (-not $smoke.WaitForExit(60000)) { Stop-Process -Id $smoke.Id -Force; throw 'Windowed Demo check timed out' }
if ($smoke.ExitCode -ne 0) { throw 'Windowed Demo HTTP test failed' }
$testDir = Join-Path ([System.IO.Path]::GetTempPath()) ('d75gateway-test-' + [guid]::NewGuid())
try {
    & $exe --resources --install-defaults --data-dir $testDir
    if ($LASTEXITCODE -ne 0) { throw 'Executable bundled resource initialization failed' }
    & $exe --resources --check --data-dir $testDir
    if ($LASTEXITCODE -ne 0) { throw 'Executable bundled resource validation failed' }
    Invoke-CheckedPython -c "from pathlib import Path; import sys; from d75gateway.resource_setup import check_resources; from d75gateway.hosts import load_multi_hosts; p=Path(sys.argv[1]); c=check_resources(p); assert len(c)==7 and len(load_multi_hosts(p/'hosts'))==3010" $testDir
    foreach ($lang in @('en_US','en_GB')) {
        & $exe --callsign N0CALL --language $lang --data-dir $testDir --self-test
        if ($LASTEXITCODE -ne 0) { throw "Executable offline self-test failed: $lang" }
    }
} finally {
    if (Test-Path $testDir) { Remove-Item -Recurse -Force $testDir }
}
Invoke-CheckedPython scripts/check_docs.py
Invoke-CheckedPython scripts/package_docs.py dist
# Collect build runtime licensing files for review and redistribution.
Invoke-CheckedPython -c "from pathlib import Path; import sys,shutil,importlib.metadata as m; out=Path('dist')/'third-party-notices'; out.mkdir(exist_ok=True); src=Path(sys.base_prefix)/'LICENSE.txt'; assert src.is_file(), 'CPython LICENSE.txt missing'; shutil.copyfile(src,out/'CPython-LICENSE.txt'); d=m.distribution('pyinstaller'); files=[f for f in d.files or [] if 'license' in str(f).lower() or 'copying' in str(f).lower()]; [shutil.copyfile(d.locate_file(f),out/('PyInstaller-'+str(i)+'-'+Path(f).name)) for i,f in enumerate(files) if d.locate_file(f).is_file()]; assert any(out.glob('PyInstaller-*')), 'PyInstaller license metadata missing'"
Invoke-CheckedPython scripts/collect_gui_notices.py
$hashes = @($gui, $exe) | ForEach-Object { "$((Get-FileHash $_ -Algorithm SHA256).Hash.ToLowerInvariant())  $(Split-Path $_ -Leaf)" }
Set-Content -Path dist\SHA256SUMS.txt -Value $hashes -Encoding ascii
Write-Host "Standalone executables: $gui, $exe"
