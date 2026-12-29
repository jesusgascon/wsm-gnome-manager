"""Generate update.json from the exact checkout approved by CI.

Example: python3 make_channel.py <commit> --es 'Novedades' --en 'Changes'
Publish the JSON in a separate commit after all tests pass.
"""
import argparse
import hashlib
import json
from pathlib import Path
from actualizaciones import VERSION, REQUIRED, TESTS, manifest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('commit')
    parser.add_argument('--es',required=True)
    parser.add_argument('--en',required=True)
    args=parser.parse_args()
    base=Path(__file__).parent
    docs={str(p.relative_to(base)) for p in (base/'docs').iterdir() if p.is_file()}
    install=sorted(REQUIRED|docs)
    files=set(install)|TESTS|{'instalar.sh','check-gtk.sh','make_channel.py','CONTRIBUTING.md','gestor.svg'}
    data=dict(schema=1,version=VERSION,commit=args.commit,
              files={name:hashlib.sha256((base/name).read_bytes()).hexdigest() for name in sorted(files)},
              install=install,notes={'es':args.es,'en':args.en})
    text=json.dumps(data,ensure_ascii=False,indent=2)
    manifest(text)
    print(text)
if __name__=='__main__':
    main()
