"""Build and configure an explicitly approved local mbelib-neo 2.2.0 decoder.
No dependency download, radio use, system package installation or public packaging.
Run from the source tree: python -m scripts.setup_rx_decoder --help
"""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

from d75gateway import __version__, decoder_config
from d75gateway.resource_setup import DEFAULT_DATA_DIR

ROOT = Path(__file__).resolve().parents[1]
NATIVE_LIBS = ('libd75rx.so', 'libmbe-neo.so')


def run(args, cwd=None, env=None):
    args = [str(a) for a in args]
    print('+', subprocess.list2cmdline(args), flush=True)
    subprocess.run(args, cwd=str(cwd) if cwd else None, env=env, check=True)


def executable(value):
    found = shutil.which(str(value))
    if not found:
        raise ValueError('Required tool not found: ' + str(value))
    return Path(found).resolve()


def android_tools(args):
    default = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Android/Sdk'
    sdk = Path(args.sdk or os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') or default).resolve()
    ndk = Path(args.ndk).resolve() if args.ndk else None
    if ndk is None:
        versions = sorted((p for p in (sdk/'ndk').glob('*') if p.name.replace('.', '').isdigit()),
                          key=lambda p: tuple(map(int, p.name.split('.'))))
        if not versions:
            raise ValueError('Install Android NDK (r28 or newer recommended), or pass --ndk')
        ndk = versions[-1]
    toolchain = ndk/'build/cmake/android.toolchain.cmake'
    if not toolchain.is_file():
        raise ValueError('Android NDK toolchain not found: ' + str(toolchain))
    suffix = '.exe' if os.name == 'nt' else ''
    cmake_versions = sorted((p for p in (sdk/'cmake').glob('*') if p.name.replace('.', '').isdigit()),
                            key=lambda p: tuple(map(int, p.name.split('.'))))
    cmake = executable(args.cmake or (cmake_versions[-1]/'bin'/('cmake'+suffix) if cmake_versions else 'cmake'))
    ninja_path = cmake.parent/('ninja'+suffix)
    ninja = executable(str(ninja_path) if ninja_path.is_file() else 'ninja')
    return sdk, cmake, ['-G', 'Ninja', '-DCMAKE_MAKE_PROGRAM='+str(ninja),
                        '-DCMAKE_TOOLCHAIN_FILE='+str(toolchain), '-DANDROID_ABI=arm64-v8a',
                        '-DANDROID_PLATFORM=android-28', '-DCMAKE_BUILD_TYPE=Release']


def check_arm64(path):
    with Path(path).open('rb') as f:
        header = f.read(64)
    if len(header) < 64 or header[:6] != b'\x7fELF\x02\x01' or struct.unpack_from('<HH', header, 16) != (3, 183):
        raise ValueError('Not a little-endian ARM64 ELF shared library: ' + str(path))


def apk_libraries(apk, local=False):
    with zipfile.ZipFile(str(apk)) as archive:
        names = [n for n in archive.namelist() if n.rsplit('/', 1)[-1] in NATIVE_LIBS]
        expected = ['lib/arm64-v8a/'+n for n in NATIVE_LIBS] if local else []
        if sorted(names) != sorted(expected):
            raise ValueError('Unexpected decoder library entries: ' + repr(names))
    return names


def build(args):
    if not args.approve_local:
        raise ValueError('Review upstream licenses/patents and trust the local source/library first; then use --approve-local')
    if args.target == 'windows' and os.name != 'nt' or args.target == 'linux' and not sys.platform.startswith('linux'):
        raise ValueError('Use the native target host, or choose --target android for cross compilation')
    if args.build_apk and args.target != 'android':
        raise ValueError('--build-apk requires --target android')
    data = Path(args.data_dir).expanduser().resolve()
    sdk = None
    if args.target == 'android':
        sdk, cmake, common = android_tools(args)
    else:
        cmake = executable(args.cmake or 'cmake')
        generator = args.generator or ('Visual Studio 17 2022' if os.name == 'nt' else None)
        common = ['-G', generator] if generator else []
        if generator and generator.startswith('Visual Studio'):
            common += ['-A', 'x64']
        else:
            common += ['-DCMAKE_BUILD_TYPE=Release']
        if os.name == 'nt' and generator == 'Visual Studio 17 2022':
            vswhere = Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)'))/'Microsoft Visual Studio/Installer/vswhere.exe'
            if vswhere.is_file():
                output = subprocess.check_output([str(vswhere), '-latest', '-products', '*', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', '-property', 'installationPath'])
                if not output.strip():
                    raise ValueError('Install the MSVC C++ x64/x86 workload and Windows SDK using Visual Studio Installer')
    output = Path(args.output_dir or (data/('decoder-android-arm64' if args.target == 'android' else 'decoder'))).expanduser().resolve()
    # Never overwrite a library that might be loaded by the running gateway.
    output.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='v'+__version__+'-', dir=str(output)))
    keep = False
    try:
        with tempfile.TemporaryDirectory(prefix='d75rx-build-') as tmp:
            work = Path(tmp)
            if args.mbelib_source:
                source = Path(args.mbelib_source).expanduser().resolve(strict=True)
                if not (source/'CMakeLists.txt').is_file():
                    raise ValueError('Expected a reviewed mbelib-neo source directory')
                prefix = work/'mbelib'
                tests = 'OFF' if args.target == 'android' else 'ON'
                flags = ['-DMBELIB_BUILD_TESTS='+tests, '-DMBELIB_BUILD_EXAMPLES='+tests,
                         '-DCMAKE_INSTALL_LIBDIR=lib', '-DCMAKE_INSTALL_PREFIX='+str(prefix)]
                if args.target == 'windows':
                    # MSVC C4127 in upstream golden PCM test is treated as an error by default.
                    flags += ['-DMBELIB_WARNINGS_AS_ERRORS=OFF']
                run([cmake, '-S', source, '-B', work/'mbe']+common+flags)
                run([cmake, '--build', work/'mbe', '--config', 'Release', '--parallel'])
                if tests == 'ON':
                    ctest = executable(cmake.parent/('ctest.exe' if os.name == 'nt' else 'ctest'))
                    run([ctest, '--test-dir', work/'mbe', '-C', 'Release', '--output-on-failure'])
                run([cmake, '--install', work/'mbe', '--config', 'Release'])
            else:
                prefix = Path(args.mbelib_prefix).expanduser().resolve(strict=True)
            libs = stage/'arm64-v8a' if args.target == 'android' else stage
            libs.mkdir(exist_ok=True)
            package = next((p/'cmake/mbe-neo' for p in (prefix/'lib', prefix/'lib64') if (p/'cmake/mbe-neo').is_dir()), None)
            package_flags = ['-Dmbe-neo_DIR='+str(package)] if package else []
            run([cmake, '-S', ROOT/'scripts/rx_decoder', '-B', work/'adapter']+common+package_flags+
                ['-DCMAKE_PREFIX_PATH='+str(prefix), '-DCMAKE_INSTALL_PREFIX='+str(libs)])
            run([cmake, '--build', work/'adapter', '--config', 'Release', '--parallel'])
            run([cmake, '--install', work/'adapter', '--config', 'Release'])
            if args.target == 'windows':
                shutil.copy2(str(prefix/'bin/mbe-neo.dll'), str(libs/'mbe-neo.dll'))
                decoder = libs/'d75rx.dll'
            else:
                candidates = []
                for directory in (prefix/'lib', prefix/'lib64'):
                    candidates += list(directory.glob('libmbe-neo.so*'))
                if not candidates:
                    raise ValueError('Cannot find installed libmbe-neo.so in lib or lib64')
                for lib in candidates:
                    if args.target != 'android' or lib.name == 'libmbe-neo.so':
                        shutil.copy2(str(lib), str(libs/lib.name), follow_symlinks=True)
                decoder = libs/'libd75rx.so'
            if not decoder.is_file():
                raise ValueError('Missing installed adapter')
            if args.target == 'android':
                for name in NATIVE_LIBS:
                    check_arm64(libs/name)
                if args.build_apk:
                    env = os.environ.copy()
                    env['ANDROID_HOME'] = env['ANDROID_SDK_ROOT'] = str(sdk)
                    if args.java_home:
                        env['JAVA_HOME'] = str(Path(args.java_home).resolve(strict=True))
                    gradle = executable(args.gradle or 'gradle')
                    flags = ['-Pd75LocalDecoderDir='+str(stage)]
                    if args.build_python:
                        flags.append('-Pd75BuildPython='+str(executable(args.build_python)))
                    run([gradle, '--no-daemon']+flags+[':app:assembleDebug'], ROOT/'android', env)
                    apk = ROOT/'android/app/build/outputs/apk/debug/app-debug.apk'
                    apk_libraries(apk, local=True)
                    destination = stage/('D75Gateway-v'+__version__+'-Android-arm64-local-debug.apk')
                    shutil.copy2(str(apk), str(destination))
                    print('LOCAL debug APK:', destination, '\nExisting APK must have the same signing key for in-place upgrade.')
                print('Local Android JNI directory:', stage)
                print('Use Gradle -Pd75LocalDecoderDir="{}" :app:assembleDebug'.format(stage))
            else:
                run([sys.executable, '-m', 'scripts.check_rx_decoder', decoder], ROOT)
                decoder_config.save(data, str(decoder))
                print('Saved local decoder:', decoder)
                if os.environ.get('D75_RX_DECODER'):
                    print('WARNING: D75_RX_DECODER overrides the saved path; remove it if desired.')
                print('Restart the gateway worker to apply; no service was started.')
        keep = True
    finally:
        if not keep:
            shutil.rmtree(str(stage), ignore_errors=True)
    return stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--mbelib-prefix', help='Installed approved mbelib-neo 2.2.0 CMake package')
    group.add_argument('--mbelib-source', help='Reviewed local mbelib-neo v2.2.0 source tree')
    parser.add_argument('--approve-local', action='store_true')
    parser.add_argument('--target', choices=('windows','linux','android'), default='windows' if os.name=='nt' else 'linux')
    parser.add_argument('--data-dir', default=str(DEFAULT_DATA_DIR if os.name=='nt' else Path.home()/'.local/share/d75gateway'))
    parser.add_argument('--output-dir')
    parser.add_argument('--cmake')
    parser.add_argument('--generator')
    parser.add_argument('--sdk')
    parser.add_argument('--ndk')
    parser.add_argument('--gradle')
    parser.add_argument('--java-home')
    parser.add_argument('--build-python', help='Chaquopy host Python 3.13 executable (optional)')
    parser.add_argument('--build-apk', action='store_true')
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        parser.exit(1, 'Local decoder setup failed: {}\nExisting configuration unchanged unless a new decoder was saved.\n'.format(exc))


if __name__ == '__main__':
    main()
