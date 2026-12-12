"""Application-wide UI language; independent of station and voice settings."""
import json
from pathlib import Path
from d75gateway.web.control import UI_LANGS, web_atomic_json


class LanguagePreference:
    def __init__(self, path, fallback, log):
        self.path = Path(path)
        self.language = fallback
        self.log = log
        self.saved = None
        try:
            with self.path.open(encoding='utf-8') as stream:
                raw = stream.read(257)
            if len(raw) > 256:
                raise ValueError('UI preferences too large')
            data = json.loads(raw)
            if not isinstance(data, dict) or set(data) != {'ui_language'} or data['ui_language'] not in UI_LANGS:
                raise ValueError('Invalid UI language preference')
            self.language = data['ui_language']
            self.saved = True
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as exc:
            self.saved = False
            log('UI preference not restored; keeping previous default: {}'.format(exc))

    def change(self, language):
        if language not in UI_LANGS:
            raise ValueError('Invalid UI language')
        # Publish to RAM only after the file is atomically committed. The HTTP
        # caller reports a write failure rather than acknowledging persistence.
        web_atomic_json(self.path, {'ui_language': language})
        self.language = language
        self.saved = True
