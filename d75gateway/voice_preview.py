"""Offline D-STAR voice preview on a TH-D75; never opens a reflector socket.
Dry run by default. Stop both D75Link and any running D75Gateway before --play.
"""
import argparse
import re
import select
import socket
import subprocess
import time
from pathlib import Path

from d75gateway.mmdvm import (EOT, FrameParser, HEADER_GAP, NULL_SLOW,
                             SILENCE, SYNC, VOICE_INTERVAL, frame, make_header, validate)
from d75gateway.runner import ensure_stopped
from d75gateway.voice_builder import read_frame_file


def packets_from_raw(data, callsign, module='C'):
    if not data or len(data) % 9 or len(data) > 4500:
        raise ValueError('Expected 1-500 raw 9-byte D-STAR voice frames')
    audio = [SILENCE] * 40 + [data[i:i+9] for i in range(0,len(data),9)] + [SILENCE] * 40
    packets = [make_header(callsign, module)] + [
        frame(0x11, voice + (SYNC if i % 21 == 0 else NULL_SLOW))
        for i, voice in enumerate(audio)] + [EOT]
    validate(packets)
    return packets


def play_stream(sock, packets, settle=.35):
    validate(packets)
    parser = FrameParser()
    def wait(seconds):
        deadline = time.monotonic() + seconds
        while True:
            ready, _, _ = select.select([sock], [], [], max(0, deadline-time.monotonic()))
            if not ready:
                return
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError('Radio disconnected')
            for packet in parser.feed(chunk):
                if packet[2] in (0x10, 0x11):
                    raise RuntimeError('Radio busy; preview aborted')
                if packet[2] == 0x7f:
                    raise RuntimeError('Radio returned NAK; preview aborted')
            if time.monotonic() >= deadline:
                return
    started = False
    try:
        wait(settle)
        started = True
        sock.sendall(packets[0])
        delay = HEADER_GAP
        previous = time.monotonic()
        for packet in packets[1:]:
            wait(max(0, previous + delay - time.monotonic()))
            now = time.monotonic()
            if now - previous - delay > .15:
                raise RuntimeError('Playback timing overrun; preview aborted')
            sock.sendall(packet)
            if time.monotonic() - now > .15:
                raise RuntimeError('Bluetooth send stalled; preview aborted')
            previous = now
            delay = VOICE_INTERVAL
        started = False
    finally:
        if started:
            try:
                sock.sendall(EOT)
            except OSError:
                pass


def play_radio(address, packets):
    if not hasattr(socket, 'AF_BLUETOOTH') or not hasattr(socket, 'BTPROTO_RFCOMM'):
        raise RuntimeError('Linux Python Bluetooth RFCOMM support is unavailable')
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as guard:
        # Same exclusive radio lock as the main network runner.
        try:
            guard.bind('\0d75gateway-' + address.upper().replace(':', ''))
        except OSError as exc:
            raise RuntimeError('Radio is locked by another gateway; stop it first') from exc
        ensure_stopped()
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM) as radio:
            radio.settimeout(12)
            radio.connect((address, 2))
            radio.settimeout(.5)
            play_stream(radio, packets)
            time.sleep(.2)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dstar', type=Path, required=True)
    p.add_argument('--callsign', required=True)
    p.add_argument('--local-module', default='C')
    p.add_argument('--address')
    p.add_argument('--play', action='store_true')
    a = p.parse_args()
    if a.play and (not a.address or not re.fullmatch(r'(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}',a.address)):
        p.error('--play requires a valid --address')
    try:
        data = read_frame_file(a.dstar)
        packets = packets_from_raw(data,a.callsign.upper(),a.local_module.upper())
        print('{} raw frames, {:.2f}s; with silence {:.2f}s'.format(len(data)//9,len(data)/450.,(len(packets)-2)*.02),flush=True)
        if a.play:
            print('Local test only; no real reflector status or network connection.',flush=True)
            play_radio(a.address,packets)
            print('Preview sent; verify sound on TH-D75.')
        else:
            print('Dry run passed; no Bluetooth or network opened.')
    except KeyboardInterrupt:
        p.exit(130,'Interrupted.\n')
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        p.exit(1,'ERROR: {}\n'.format(exc))


if __name__ == '__main__':
    main()
