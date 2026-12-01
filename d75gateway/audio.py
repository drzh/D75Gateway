"""Pre-encoded AMBE banks, phrase construction and local announcements."""

from pathlib import Path
import re

from d75gateway.mmdvm import EOT, NULL_SLOW, SILENCE, SYNC, frame, make_header, validate


class VoiceBank:
    def __init__(self, directory, language):
        directory = Path(directory)
        raw = (directory / (language + ".ambe")).read_bytes()
        if not raw.startswith(b"AMBE") or (len(raw) - 4) % 9:
            raise ValueError("Invalid AMBE signature or frame alignment")
        self.raw = raw[4:]
        self.count = len(self.raw) // 9
        self.index = {}
        for line in (directory / (language + ".indx")).read_text(
                encoding="ascii").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            word, start, length = line.split()
            start, length = int(start), int(length)
            if (word in self.index or start < 0 or length <= 0
                    or start + length > self.count):
                raise ValueError("Invalid index entry: " + line)
            self.index[word] = (start, length)

    def word(self, word):
        if word not in self.index:
            raise ValueError("No AMBE entry for " + word)
        start, length = self.index[word]
        return [self.raw[9*i:9*i+9] for i in range(start, start + length)]


def phrase(bank, event, reflector=None):
    if event in ("linked", "linking"):
        if not reflector or not re.fullmatch(r"(REF|XRF|DCS|XLX)[0-9]{3}[A-Z]", reflector):
            raise ValueError("Use a 7-character reflector/module, e.g. REF030C")
        # Both supplied banks have 'linked'/'linking' and '2', not 'linkedto'.
        first = [event + "to"] if event + "to" in bank.index else [event, "2"]
        return first + list(reflector)
    if reflector:
        raise ValueError("A reflector is only used for linked/linking")
    if event not in ("notlinked", "isbusy"):
        raise ValueError("Unsupported event")
    return [event]


def announcement(bank, event, reflector, callsign, local_module="C"):
    tokens = phrase(bank, event, reflector)
    # 0.8 s each of leading/trailing silence; no slow-data text at this stage.
    audio = [SILENCE] * 40
    for token in tokens:
        audio.extend(bank.word(token))
    audio.extend([SILENCE] * 40)
    frames = [make_header(callsign, local_module)]
    frames += [frame(0x11, voice + (SYNC if i % 21 == 0 else NULL_SLOW))
               for i, voice in enumerate(audio)]
    frames.append(frame(0x13))
    return frames, tokens


VOICE_LANGS = ('en_US', 'en_GB', 'zh_CN_female', 'zh_CN_male')

def migrate_voice(language, banks):
    if language == 'zh_CN':
        return next((name for name in ('zh_CN_female', 'zh_CN_male', 'en_US', 'en_GB') if name in banks), 'zh_CN_female')
    return language


def check_bank(bank, chinese=False):
    required = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789') | {'linked', 'linking', 'notlinked', 'isbusy'}
    if not chinese and not {'linkedto', 'linkingto'}.issubset(bank.index):
        required.add('2')
    missing = required - bank.index.keys()
    if missing:
        raise ValueError('Missing voice tokens: ' + ', '.join(sorted(missing)))
    return bank


def web_banks(audio_dir, voice_dir, default_bank, default_language, log):
    banks = ({default_language: check_bank(default_bank, default_language.startswith('zh_'))}
             if default_bank is not None else {})
    for name in VOICE_LANGS:
        if name in banks:
            continue
        for directory in (voice_dir, audio_dir):
            if not directory:
                continue
            try:
                banks[name] = check_bank(VoiceBank(directory, name), name.startswith('zh_'))
                break
            except FileNotFoundError:
                continue
            except (ValueError, OSError) as exc:
                log('Ignoring invalid optional voice bank {}: {}'.format(name, exc))
    if default_bank is not None and 'en_US' not in banks and 'en_GB' not in banks:
        raise ValueError('At least one English fallback voice bank is required')
    return banks


def web_announcement(bank, language, event, target, mode, callsign, module):
    if language.startswith('zh_'):
        tokens = [event]
        if target and mode == 'full':
            tokens += ([target] if target in bank.index else
                       ([target[:3]] if target[:3] in bank.index else list(target[:3])) + list(target[3:]))
    elif mode == 'short' and event in ('linked', 'linking'):
        tokens = [event]
    else:
        tokens = phrase(bank, event, target)
    # Same 20ms voice framing and silence padding as the proven v0.6.
    audio = [SILENCE] * 40
    for token in tokens:
        audio.extend(bank.word(token))
    audio.extend([SILENCE] * 40)
    packets = [make_header(callsign, module)] + [
        frame(0x11, v + (SYNC if i % 21 == 0 else NULL_SLOW)) for i, v in enumerate(audio)] + [EOT]
    validate(packets)
    return packets, tokens
