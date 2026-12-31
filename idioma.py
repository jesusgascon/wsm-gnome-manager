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


def local_section(name, content):
    if name == 'SECURITY.md':
        english, marker, spanish = content.partition('## Español')
        if marker:
            return spanish if active == 'es' else english.partition('## English')[2]
    return content


def help_line(line):
    """Plain GTK text for the subset used in the bundled guides."""
    import re
    if line.startswith(('[English](README.md)', '[Guía en español](GUIA.md)')):
        return ''
    line = re.sub(r'\[!\[([^\]]*)\]\(docs/screenshots/[^)]+\)\]\([^)]+\)', r'\1', line)
    def plain(match):
        if match[1] is not None:
            return match[1]
        if match[2] is not None:
            return match[2]
        return ''
    line = re.sub(r'`([^`]+)`|\[([^\]]+)\]\([^)]+\)|\*\*', plain, line)
    if line.startswith('|'):
        line = ' · '.join(cell.strip() for cell in line.strip('|').split('|'))
    return '• ' + line[2:] if line.startswith('- ') else line


def doctor_row(code, name, detail):
    names = {'Display':tr('Pantalla'), 'Clipboard':tr('Portapapeles'),
             'Disk':tr('Disco'), 'Service':tr('Servicio')}
    states = {'ok':tr('Correcto'), 'note':tr('Nota'), 'info':tr('Información'),
              'warn':tr('Aviso'), 'warning':tr('Aviso'), 'error':tr('Error'),
              'fail':tr('Fallo')}
    details = {'ready':tr('Disponible'), 'running':tr('En ejecución'),
               'set up':tr('Configurado'),
               'ssh, scp and ssh-keygen found':tr('Se han encontrado ssh, scp y ssh-keygen.'),
               'This compositor has no data-control protocol: the clipboard goes through X11.':
               tr('WSM usa X11 para el portapapeles porque el compositor no ofrece el protocolo data-control.')}
    detail = detail.strip()
    if detail.startswith('ready ('):
        detail = tr('Disponible') + detail[5:]
    elif name == 'Disk' and ' GB free in ' in detail:
        detail = detail.replace(' GB free in ', tr(' GB libres en '), 1)
    else:
        detail = details.get(detail, detail)
    return names.get(name, name) + ' · ' + states.get(code.lower(), code), detail
