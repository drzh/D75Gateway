"""Verify the APK version, signing mode and certificate; emit no key material."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess

from d75gateway import __version__


def validate(signers, badging, mode, expected='', version=__version__):
    if mode not in ("signed", "preview"):
        raise ValueError("Invalid signing mode")
    digests = re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})\s*$', signers, re.M)
    if len(digests) != 1:
        raise ValueError('Expected exactly one APK signing certificate')
    digest = digests[0].lower()
    code = sum(int(n)*factor for n, factor in zip(version.split('.'), (10000, 100, 1)))
    if not re.search(r"^package: name='org\.d75gateway\.preview' versionCode='{}' versionName='{}'(?:\s|$)".format(code, re.escape(version)), badging, re.M):
        raise ValueError('APK application ID or version does not match the shared core')
    debug = bool(re.search(r'^application-debuggable\s*$', badging, re.M))
    if debug != (mode == 'preview'):
        raise ValueError('APK debuggable flag does not match signing mode')
    expected = expected.replace(':', '').strip().lower()
    if expected and (mode != 'signed' or expected != digest):
        raise ValueError('APK certificate differs from pinned release certificate')
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('--sdk', type=Path, required=True)
    args = parser.parse_args()
    mode = {'D75Gateway-Android-arm64-signed.apk':'signed', 'D75Gateway-Android-arm64-preview.apk':'preview'}.get(args.apk.name)
    if not mode:
        parser.error('Unexpected APK filename')
    from scripts.setup_rx_decoder import apk_libraries
    apk_libraries(args.apk, local=False)
    tools = args.sdk / 'build-tools/35.0.0'
    def run(tool, *argv):
        return subprocess.check_output([str(tools/tool), *argv, str(args.apk)], encoding='utf-8')
    digest = validate(run('apksigner','verify','--print-certs'), run('aapt','dump','badging'), mode,
                      os.environ.get('D75_ANDROID_CERT_SHA256',''))
    report = 'version={}\nmode={}\ncertificate_sha256={}\napk_sha256={}\n'.format(
        __version__, mode, digest, hashlib.sha256(args.apk.read_bytes()).hexdigest())
    args.apk.with_suffix('.signer.txt').write_text(report, encoding='ascii')
    print(report, end='')


if __name__ == '__main__':
    main()
