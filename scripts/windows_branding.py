"""Generate an original small radio icon and version resource for both EXEs."""
from pathlib import Path
from PIL import Image, ImageDraw
from d75gateway import __version__

out = Path('build/branding')
out.mkdir(parents=True, exist_ok=True)
image = Image.new('RGBA', (256,256), '#123149')
draw = ImageDraw.Draw(image)
draw.line((128,116,128,216), fill='white', width=18)
draw.line((80,216,176,216), fill='white', width=15)
draw.ellipse((108,96,148,136), fill='#83dfc2')
for i in (24,60):
    draw.arc((i,i,256-i,256-i),200,340,fill='#83dfc2',width=15)
image.save(out/'radio.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
v=tuple(map(int,__version__.split('.')))+(0,)
(out/'version.txt').write_text('''VSVersionInfo(ffi=FixedFileInfo(filevers={v},prodvers={v},mask=0x3f,flags=0x0,OS=0x40004,fileType=0x1,subtype=0x0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[StringStruct('FileDescription','D75Gateway Digital Voice Gateway'),StringStruct('FileVersion','{s}'),StringStruct('ProductName','D75Gateway'),StringStruct('ProductVersion','{s}')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])'''.format(v=v,s=__version__),encoding='utf-8')
