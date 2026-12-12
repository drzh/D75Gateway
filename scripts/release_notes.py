"""Combine the current paired release notes for a GitHub draft release."""
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from d75gateway import __version__

LINK = re.compile(r'\]\(([^)]+)\)')


def release_notes():
    tag = 'v'+__version__
    stem = 'release-notes-'+tag
    parts = []
    for suffix in ('.md','.en.md'):
        file = ROOT/'docs'/(stem+suffix)
        # Drop document-local language navigation; release has in-page links.
        text = '\n'.join(file.read_text(encoding='utf-8').splitlines()[2:])
        # Link to the versioned repository instead of the release page itself.
        def absolute(match):
            value = match.group(1)
            if urlsplit(value).scheme or value.startswith('#'):
                return match.group(0)
            relative = (file.parent/value).resolve().relative_to(ROOT).as_posix()
            return '](https://github.com/drzh/D75Gateway/blob/{}/{})'.format(tag,relative)
        text = LINK.sub(absolute,text)
        text = text.replace('# D75Gateway '+tag, '## '+('简体中文' if suffix=='.md' else 'English'),1)
        text = re.sub(r'^## (?!简体中文$|English$)', '### ',text,flags=re.M)
        parts.append(text)
    return '# D75Gateway '+tag+'\n\n[简体中文](#简体中文) | [English](#english)\n\n'+'\n\n---\n\n'.join(parts)+'\n'


if __name__ == '__main__':
    Path(sys.argv[1]).write_text(release_notes(),encoding='utf-8')
