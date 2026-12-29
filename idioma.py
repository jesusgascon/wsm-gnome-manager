import os,json,tempfile
from pathlib import Path
prefs=Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'wsm-mantenimiento'/'language'
codes=('auto','es','en')
try: choice=prefs.read_text().strip()
except OSError: choice='auto'
if choice not in codes:choice='auto'
def detect(env):
 locale=next((env.get(k) for k in ('LC_ALL','LC_MESSAGES','LANG') if env.get(k)),'C')
 for item in (env.get('LANGUAGE') or '').split(':')+[locale]:
  code=item.lower().split('.')[0].replace('-','_').split('_')[0]
  if code in ('es','en'):return code
 return 'es'
active=detect(os.environ) if choice=='auto' else choice
strings=json.loads(Path(__file__).with_name('en.json').read_text())
def tr(s):return strings.get(s,s) if active=='en' else s
def save(code):
 if code not in codes:raise ValueError(code)
 prefs.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(mode='w',dir=prefs.parent,delete=False) as f:
  f.write(code)
 os.replace(f.name,prefs)
