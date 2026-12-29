from pathlib import Path
import os,json,subprocess,sys
def binary(root):
    return next((root/d/'wsm' for d in ('build/main/bin','build/bin','bin') if (root/d/'wsm').is_file() and os.access(root/d/'wsm',os.X_OK)),None)
def device(path):
    p=subprocess.run(['findmnt','-rn','-o','UUID','--target',str(path)],capture_output=True,text=True)
    if p.returncode or not p.stdout.strip():
        raise RuntimeError(f'No se pudo identificar el volumen de {path}. Comprueba el montaje.')
    return p.stdout.strip()
def detect():
    h=Path.home()
    explicit=os.getenv('WSM_ROOT')
    roots=[Path(explicit).expanduser()] if explicit else [h/'WSM-linux-port',h/'WSM']
    valid=[]
    for p in roots:
        if binary(p) and (p/'runtime/reims-ctl/vms/wsm-default/vm.toml').is_file():
            valid.append(p.resolve())
    if len(set(valid))!=1:
        raise RuntimeError('No se encontró una instalación única con wsm y wsm-default/vm.toml. Rutas comprobadas: '+', '.join(map(str,roots))+'\nIndica la ruta con WSM_ROOT=/ruta/a/WSM bash instalar.sh')
    root=valid[0]
    vm=root/'runtime/reims-ctl/vms/wsm-default'
    if not (vm/'disk.qcow2').is_file():raise RuntimeError('Falta el disco de la máquina en '+str(vm))
    return dict(root=str(root),uuid=device(root),vm_uuid=device(vm))
def profile():
    p=Path(__file__).with_name('equipo.json')
    return json.loads(p.read_text()) if p.is_file() else detect()
if __name__=='__main__':
    try:cfg=detect()
    except (OSError,RuntimeError) as e:sys.exit(str(e))
    print('WSM:',cfg['root'])
    Path(sys.argv[1]).write_text(json.dumps(cfg))
