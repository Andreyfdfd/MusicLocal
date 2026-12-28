param(
    [string]$Python = 'python',
    [ValidatePattern('^[A-Za-z0-9._-]+\.exe$')]
    [string]$InstallerName = 'MusicLocal-2.3.0-Setup.exe'
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Split-Path -Parent $PSScriptRoot)

$work = Join-Path $PWD 'build-staging/music-local-2.3.0'
$output = Join-Path $PWD 'release'
New-Item -ItemType Directory -Force -Path $work, $output | Out-Null
$vlc = Join-Path $work 'vlc-3.0.24-win64.zip'
if (-not (Test-Path -LiteralPath $vlc)) {
    Invoke-WebRequest -TimeoutSec 180 -Uri 'https://download.videolan.org/pub/videolan/vlc/3.0.24/win64/vlc-3.0.24-win64.zip' -OutFile $vlc
}

Write-Progress -Activity 'Music Local 2.3.0' -Status 'PyInstaller' -PercentComplete 10
& $Python prepare_exact_icon.py
& $Python -m PyInstaller --noconfirm --clean --distpath (Join-Path $work 'dist') --workpath (Join-Path $work 'pyinstaller') 'Local Music.spec'

$app = Join-Path $work 'dist/YandexMusicLocal'
$uninstall = Join-Path $app 'Uninstall.exe'
$csc = Join-Path $env:WINDIR 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$compilerArgs = @('/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/reference:System.dll',
    '/reference:System.Core.dll', '/reference:System.Drawing.dll', '/reference:System.Windows.Forms.dll',
    '/reference:Microsoft.CSharp.dll', "/win32icon:$((Resolve-Path 'local_music.ico').Path)", "/out:$uninstall",
    (Resolve-Path 'installer/Uninstall.cs').Path)
& $csc @compilerArgs
$uninstallTest = Start-Process -FilePath $uninstall -ArgumentList '--self-test' -WindowStyle Hidden -Wait -PassThru
if ($uninstallTest.ExitCode -ne 0) { throw "Uninstaller self-test failed ($($uninstallTest.ExitCode))." }

$package = Join-Path $work 'MusicLocal-Package.zip'
$dotnetRoot = Split-Path -Parent (Get-Command dotnet).Source
Write-Progress -Activity 'Music Local 2.3.0' -Status 'VLC + package' -PercentComplete 45
& $Python scripts/package-release.py --app $app --vlc $vlc --dotnet $dotnetRoot --output $package

$published = Join-Path $work 'setup'
$intermediate = (Join-Path $work 'dotnet-obj') + [IO.Path]::DirectorySeparatorChar
$dotnetOutput = (Join-Path $work 'dotnet-bin') + [IO.Path]::DirectorySeparatorChar
$publishArgs = @('publish', 'installer/LocalMusicSetup.csproj', '--configuration', 'Release', '--runtime', 'win-x64',
    '--self-contained', 'true', "-p:PackageZip=$package", "-p:BaseIntermediateOutputPath=$intermediate",
    "-p:BaseOutputPath=$dotnetOutput", '-p:DebugType=None', '-p:DebugSymbols=false', '--output', $published)
Write-Progress -Activity 'Music Local 2.3.0' -Status 'Setup' -PercentComplete 75
dotnet @publishArgs

$setup = Join-Path $published 'Setup.exe'
$test = Start-Process -FilePath $setup -ArgumentList '--self-test' -WindowStyle Hidden -Wait -PassThru
if ($test.ExitCode -ne 0) { throw "Installer self-test failed ($($test.ExitCode))." }
$name = $InstallerName
$installer = Join-Path $output $name
Copy-Item -LiteralPath $setup -Destination $installer -Force
$hash = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $name" | Set-Content -LiteralPath "$installer.sha256" -Encoding ASCII
Write-Host "$installer ($((Get-Item -LiteralPath $installer).Length) bytes)"
Write-Host "SHA-256 $hash"
Write-Progress -Activity 'Music Local 2.3.0' -Completed
