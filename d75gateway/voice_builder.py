#!/usr/bin/env python3
"""Offline pack builder for D75Gateway v0.8. Run on a development PC.
TTS generation needs internet; playback of the resulting bank does not.
No bundled codecs or speech data. Requires edge-tts, ffmpeg, xombe-enc
when generating; --from-dstar can package existing raw 9-byte air frames.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import math
import struct
import tempfile

WORDS = {'linked':'已连接','linking':'正在连接','notlinked':'当前未连接反射器',
         'isbusy':'信道忙，请稍候','REF':'R E F','XRF':'X R F','DCS':'D C S','XLX':'X L X'}
WORDS.update(zip('0123456789','零一二三四五六七八九'))
WORDS.update((c,c) for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ')
NAMES=('zh_CN','zh_CN_female','zh_CN_male')
SAMPLE_TEXT = "中文语音测试。已连接 X L X 零零二 A。"

def run(argv):
    subprocess.run([str(a) for a in argv],check=True)

def read_frame_file(path):
    data=Path(path).read_bytes()
    if not data or len(data)%9 or len(data)>9*500:
        raise ValueError('Invalid D-STAR frame length: '+str(path))
    return data

def package(source, destination, name, overwrite=False, words=None):
    source,destination=Path(source),Path(destination)
    destination.mkdir(parents=True,exist_ok=True)
    out=destination/(name+'.ambe'); idx=destination/(name+'.indx')
    if not overwrite and (out.exists() or idx.exists()):
        raise ValueError('Output exists; choose a new directory or use --overwrite')
    raw=bytearray(b'AMBE'); lines=[]; offset=0
    for token in (WORDS if words is None else words):
        data=read_frame_file(source/(token+'.dstar')); n=len(data)//9
        lines.append('{} {} {}'.format(token,offset,n)); offset+=n; raw.extend(data)
    with tempfile.TemporaryDirectory(dir=str(destination)) as td:
        a=Path(td)/out.name; b=Path(td)/idx.name
        a.write_bytes(raw); b.write_text('\n'.join(lines)+'\n',encoding='ascii')
        os.replace(str(a),str(out)); os.replace(str(b),str(idx))
    print('Created {} and {}: {} tokens, {} frames ({:.1f}s)'.format(out,idx,len(lines),offset,offset*.02))
    return out,idx

def compact_pcm(raw, edge_ms=30, tail_ms=None, silence_db=-50):
    """Trim only outer quiet PCM blocks, keep onset/offset guards, not inner pauses.

    Input: signed little-endian mono 8 kHz. Output: whole 20 ms blocks.
    A low RMS threshold plus conservative guard preserves soft consonants better
    than dropping AMBE frames after encoding. No amplitude/speed change.
    """
    if not raw or len(raw) % 2:
        raise ValueError('Invalid PCM output')
    samples = struct.unpack('<{}h'.format(len(raw)//2), raw)
    threshold = 32768 * 10 ** (silence_db / 20.0)
    block = 80  # 10 ms
    active = []
    for i in range(0, len(samples), block):
        chunk = samples[i:i+block]
        rms = math.sqrt(sum(v*v for v in chunk)/len(chunk))
        if rms >= threshold:
            active.append(i)
    if not active:
        raise ValueError('TTS produced no audible PCM above silence threshold')
    before, after = edge_ms * 8, (edge_ms if tail_ms is None else tail_ms) * 8
    start, end = active[0]-before, min(len(samples), active[-1]+block)+after
    result = (b'\0' * (2 * max(0,-start)) + raw[2*max(0,start):2*min(len(samples),end)]
              + b'\0' * (2*max(0,end-len(samples))))
    return result + b'\0' * ((-len(result)) % 320)


def target_text(target):
    return ' '.join(target[:3]) + ' ' + ''.join(WORDS[c] for c in target[3:6]) + ' ' + target[6]


def generate(args, work, words=None):
    words = WORDS if words is None else words
    for program in (args.tts,args.ffmpeg,args.encoder):
        if not shutil.which(program): raise ValueError('Executable not found: '+program)
    work.mkdir(parents=True,exist_ok=True)
    # Do not silently reuse cache created with a different voice or rate.
    trim = not getattr(args, 'no_trim', False)
    edge = getattr(args, 'edge_ms', 30)
    tail = getattr(args, 'phrase_tail_ms', 120)
    threshold = getattr(args, 'silence_db', -50)
    config=dict(voice=args.voice,rate=args.rate,words=words,
                trim_schema=1, trim=trim, edge_ms=edge, phrase_tail_ms=tail,
                silence_db=threshold, encoder=args.encoder)
    mf=work/'manifest.json'
    if mf.exists() and json.loads(mf.read_text(encoding='utf-8'))!=config:
        raise ValueError('Work directory has different settings; use a new --work-dir')
    if not mf.exists() and any(work.iterdir()):
        raise ValueError('Nonempty work directory without manifest; choose a new --work-dir')
    mf.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
    for token,text in words.items():
        encoded=work/(token+'.dstar')
        if encoded.exists():
            read_frame_file(encoded); continue

        message = 'Generating {}: {}'.format(token, text)

        try:
            print(message, flush=True)
        except UnicodeEncodeError:
            print(
                message.encode('ascii', errors='backslashreplace').decode('ascii'),
                flush=True
            )

        mp3=work/(token+'.mp3'); pcm=work/(token+'.raw'); tmp=work/(token+'.tmp.dstar')
        run([args.tts,'--voice',args.voice,'--rate='+args.rate,'--text',text,'--write-media',mp3])
        run([args.ffmpeg,'-nostdin','-hide_banner','-loglevel','error','-y','-i',mp3,
             '-ar','8000','-ac','1','-c:a','pcm_s16le','-f','s16le',pcm])
        raw=pcm.read_bytes()
        if not raw or len(raw)%2: raise ValueError('Invalid PCM output: '+token)
        # Compact each token before encoding, keep D-STAR 20 ms pacing unchanged.
        if trim:
            raw = compact_pcm(raw, edge, tail if token in ('linked','linking') else edge, threshold)
        pcm.write_bytes(raw+b'\0'*((-len(raw))%320))
        if tmp.exists():
            tmp.unlink()
        run([args.encoder,'--dstar',pcm,tmp])
        data = read_frame_file(tmp)
        # The encoder has internal delay; tolerate small end-padding differences.
        expected = pcm.stat().st_size // 320
        actual = len(data) // 9
        if abs(actual - expected) > 5:
            raise ValueError('Encoder frame count mismatch for {}: expected about {}, got {}'.format(token,expected,actual))
        os.replace(str(tmp),str(encoded))

def self_test():
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'in'; dst=Path(td)/'out'; src.mkdir()
        expected=b'AMBE'; offset=0
        for i,token in enumerate(WORDS):
            data=bytes([i])*9*(1+i%3); (src/(token+'.dstar')).write_bytes(data); expected+=data
        a,b=package(src,dst,'zh_CN')
        assert a.read_bytes()==expected
        for i,line in enumerate(b.read_text().splitlines()):
            key,start,n=line.split(); assert key==list(WORDS)[i] and int(start)==offset and int(n)==1+i%3
            offset+=int(n)
        assert offset==(len(expected)-4)//9
        (src/'linked.dstar').write_bytes(b'bad')
        try: package(src,dst,'zh_CN',True); raise AssertionError('bad frame accepted')
        except ValueError: pass
        assert a.read_bytes()==expected
    print('PASS: synthetic packaging/offset and invalid frame checks; no actual TTS or AMBE codec test')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--self-test',action='store_true')
    p.add_argument('--sample',action='store_true',help='Encode one Mandarin test sentence into preview.dstar in --work-dir, without creating a production bank')
    p.add_argument('--name',choices=NAMES,default='zh_CN_female')
    p.add_argument('--voice',default='zh-CN-XiaoxiaoNeural')
    p.add_argument('--rate',default='+5%')
    p.add_argument('--no-trim',action='store_true',help='Preserve TTS outer silence (legacy behavior)')
    p.add_argument('--edge-ms',type=int,default=30,help='Quiet guard on each token edge (default 30 ms)')
    p.add_argument('--phrase-tail-ms',type=int,default=120,help='Guard after linked/linking (default 120 ms)')
    p.add_argument('--silence-db',type=float,default=-50,help='PCM RMS threshold in dBFS (default -50)')
    p.add_argument('--favorite',action='append',default=[],help='Optional whole identifier clip, e.g. XLX002A; repeatable')
    p.add_argument('--sample-assembled',action='store_true',help='Test actual compact token composition; writes preview.dstar')
    p.add_argument('--work-dir',default='d75-voice-work')
    p.add_argument('--output-dir',default='d75-voices')
    p.add_argument('--from-dstar',help='Directory of existing TOKEN.dstar files; skip TTS and encoding')
    p.add_argument('--tts',default='edge-tts'); p.add_argument('--ffmpeg',default='ffmpeg'); p.add_argument('--encoder',default='xombe-enc')
    p.add_argument('--overwrite',action='store_true')
    a=p.parse_args()
    try:
        if a.self_test: self_test(); return
        if not re.fullmatch(r'[+-][0-9]{1,2}%',a.rate): raise ValueError('Use rate such as --rate=-5%')
        if not (0 <= a.edge_ms <= 250 and 0 <= a.phrase_tail_ms <= 500 and -70 <= a.silence_db <= -25):
            raise ValueError('Invalid trim settings; edge 0-250 ms, phrase tail 0-500 ms, threshold -70 to -25 dBFS')
        if len(a.favorite)>100 or any(not re.fullmatch(r'(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]', x) for x in a.favorite):
            raise ValueError('Use uppercase 7-character --favorite identifiers (max 100)')
        if a.sample and a.sample_assembled:
            raise ValueError('Choose one sample mode')
        src=Path(a.from_dstar or a.work_dir)
        if a.sample_assembled:
            if a.from_dstar or a.favorite:
                raise ValueError('--sample-assembled cannot be combined with --from-dstar or --favorite')
            tokens = ['linked','XLX','0','0','2','A']
            generate(a,src,{k:WORDS[k] for k in tokens})
            raw = b''.join(read_frame_file(src/(k+'.dstar')) for k in tokens)
            if len(raw)>9*500:
                raise ValueError('Assembled sample exceeds 10 seconds')
            (src/'preview.dstar').write_bytes(raw)
            print('Assembled sample ready: {} ({:.2f}s)'.format(src/'preview.dstar',len(raw)/9*.02))
            return
        if a.sample:
            if a.from_dstar:
                raise ValueError('--sample cannot be combined with --from-dstar')
            generate(a,src,{'preview':SAMPLE_TEXT})
            print('Sample ready: {} (test only; not a production voice bank)'.format(src/'preview.dstar'))
            return
        words = dict(WORDS)
        words.update((target, target_text(target)) for target in a.favorite)
        if not a.from_dstar: generate(a,src,words)
        package(src,a.output_dir,a.name,a.overwrite,words)
    except (OSError,ValueError,subprocess.CalledProcessError) as e:
        p.exit(1,'ERROR: {}\n'.format(e))
if __name__=='__main__': main()
