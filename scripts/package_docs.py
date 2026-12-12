"""Copy both languages into a Windows artifact without breaking language links."""
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r'\]\(([^)]+)\)')
ROOT_GUIDES = {'windows': 'README-Windows', 'configuration': 'configuration',
               'monitoring': 'monitoring', 'windows-launcher': 'windows-launcher'}


def package(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    docs = output / 'docs'
    docs.mkdir(exist_ok=True)
    for file in sorted((ROOT/'docs').glob('*.md')):
        shutil.copyfile(file, docs/file.name)
    for name in ('README','NOTICE','CHANGELOG','CONTRIBUTING','AGENTS'):
        for suffix in ('.md','.en.md'):
            shutil.copyfile(ROOT/(name+suffix), output/(name+suffix))
    for source, dest in ROOT_GUIDES.items():
        for suffix in ('.md','.en.md'):
            file = ROOT/'docs'/(source+suffix)
            text = file.read_text(encoding='utf-8')
            def rebase(m):
                raw = m.group(1)
                parsed = urlsplit(raw)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    return m.group(0)
                relative = (file.parent / parsed.path).resolve().relative_to(ROOT).as_posix()
                if relative in ('docs/'+source+'.md','docs/'+source+'.en.md'):
                    relative = dest + ('.en.md' if relative.endswith('.en.md') else '.md')
                return ']('+relative+('#'+parsed.fragment if parsed.fragment else '')+')'
            (output/(dest+suffix)).write_text(LINK.sub(rebase,text),encoding='utf-8')


if __name__ == '__main__':
    package(sys.argv[1])
