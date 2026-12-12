"""Validate the checked-in bilingual Markdown pairs and relative Markdown links."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\]\(([^)]+)\)')


def check(root=ROOT):
    docs = sorted(root.glob('*.md')) + sorted((root/'docs').glob('*.md')) + sorted((root/'d75gateway/resources').glob('*.md'))
    files = set(docs)
    errors = []
    for file in docs:
        other = file.with_name(file.name.replace('.en.md', '.md') if file.name.endswith('.en.md') else file.stem+'.en.md')
        text = file.read_text(encoding='utf-8')
        if other not in files:
            errors.append('{}: missing paired file {}'.format(file.relative_to(root), other.name))
        if ']('+other.name+')' not in text.splitlines()[0]:
            errors.append('{}: missing first-line reciprocal link'.format(file.relative_to(root)))
        for raw in LINK.findall(text):
            parsed = urlsplit(raw)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            target = file.parent / unquote(parsed.path)
            if not target.exists():
                errors.append('{}: missing target {}'.format(file.relative_to(root), raw))
    if errors:
        raise SystemExit('\n'.join(errors))
    print('PASS: {} bilingual Markdown pairs and local links'.format(len(docs)//2))


if __name__ == '__main__':
    check()
