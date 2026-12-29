<p align="center"><img src="docs/gestor.png" width="112" alt="Mantenimiento WSM"></p>

# Mantenimiento WSM para GNOME

[English](README.md) · [Versiones](https://github.com/jesusgascon/wsm-gnome-manager/releases) · [Cambios](CHANGELOG.md) · [Seguridad](SECURITY.md) · [Colaborar](CONTRIBUTING.md)

Gestiona tu máquina virtual de macOS desde GNOME. Puedes abrir aplicaciones de Mac en ventanas independientes, organizar sus lanzadores y crear copias de seguridad. La interfaz está disponible en español e inglés.

**Versión experimental.** Necesitas [WSM para Linux](https://github.com/kekurttel/WSM/tree/linux-port) y una máquina virtual llamada `wsm-default`. El gestor se desarrolló con WSM 0.2.9 en Ubuntu con GNOME. Otras revisiones pueden cambiar las rutas y la API.

## Antes de instalar

Este proyecto independiente utiliza la adaptación para Linux de [WSM para Windows](https://github.com/mxhm11cr/WSM). El gestor no instala WSM ni incluye macOS.

**Licencia de macOS.** El apartado 2B(iii) de la [licencia de macOS Tahoe 26](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf) permite hasta dos instancias virtuales adicionales en un ordenador de marca Apple que poseas o controles y que ya ejecute macOS. El permiso se limita a los usos indicados en ese apartado y excluye los equipos de otras marcas, incluso para uso personal.

[Software utilizado, créditos y licencias](THIRD_PARTY_NOTICES.md#español)

**Desarrollo con IA.** [@jesusgascon](https://github.com/jesusgascon) definió las funciones, probó el gestor en Ubuntu y mantiene el proyecto. Utilizó ChatGPT de OpenAI para generar y revisar código, pruebas y documentación.

## Instalar y abrir

Necesitas Python 3.12 o posterior, GTK 4 y Libadwaita 1.3 o posterior.

Para una primera instalación sin el actualizador integrado, descarga el ZIP del commit aprobado indicado en el [manifiesto del canal estable](update.json) (GitHub: `https://github.com/jesusgascon/wsm-gnome-manager/archive/<commit>.zip`). Cierra el gestor anterior y desconecta su montaje `~/Mac` antes de instalar.

Extrae el ZIP, abre una terminal en la carpeta que contiene `instalar.sh` y revisa el script. Instala las dependencias de Ubuntu si te faltan.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 \
    desktop-file-utils libgtk-3-bin openssh-client git \
    qemu-utils xdg-user-dirs util-linux procps
```

Si WSM está en un disco externo, móntalo antes. Ejecuta lo siguiente sin `sudo`.

```bash
bash instalar.sh && gtk-launch wsm-mantenimiento-local
```

La detección automática busca en tu carpeta personal y en sistemas de archivos locales compatibles montados bajo `/media`, `/run/media` y `/mnt`, hasta 10 niveles y 50.000 directorios. Omite carpetas ocultas, copias, instantáneas, enlaces simbólicos y montajes de red o nube. Comprueba el ejecutable y los archivos de la máquina activa. Si encuentra varias instalaciones, ninguna o una ruta no habitual, indica explícitamente la carpeta que contiene `runtime` y `scripts`.

```bash
WSM_ROOT="/ruta/a/WSM" bash instalar.sh
```

Busca **Mantenimiento WSM** en GNOME. En **Herramientas → Instalación WSM detectada** puedes ver y abrir la ruta seleccionada. El gestor conserva la ruta y los identificadores de volumen; no cambia de disco automáticamente. En Configuración puedes seguir el idioma de Ubuntu o elegir español o inglés. Cierra y abre el gestor para aplicar el cambio.

## Actualizaciones integradas del gestor (2.5.0)

1. Pulsa **Actualizar** en la cabecera o **Herramientas → Actualizaciones del gestor**. El botón **Refrescar datos** conserva la función de consultar el estado local.
2. Si hay una versión más reciente en el canal estable de GitHub, consulta las novedades, pulsa **Instalar** y confirma. El gestor descarga un ZIP de un commit concreto, verifica SHA-256, ejecuta las pruebas automatizadas y una prueba GTK. Prepara otra carpeta de versión y cambia el lanzador de GNOME de forma atómica únicamente después de las comprobaciones.
3. Desconecta `~/Mac` antes de actualizar o revertir. No se ejecuta sudo, no se actualiza WSM ni macOS y no se apaga la máquina virtual. Reinicia el gestor cuando lo indique.
4. En **Reversión** selecciona una versión anterior compatible y confirma. Las carpetas anteriores se conservan; se comprueba que correspondan a la misma instalación WSM. La reversión también está disponible si GitHub no responde. Solo cambia el lanzador.
5. El canal estable confía en el repositorio oficial y HTTPS. Las sumas se publican en el mismo repositorio y no tienen firma independiente. No se instalan automáticamente commits de desarrollo.

Si vuelves a la 2.4.x, pierdes el acceso a la actualización integrada. Conserva el ZIP original de la 2.5.0. Cierra el gestor y ejecuta `bash instalar.sh reactivar` desde esa copia verificada para recuperar la 2.5.0 ya instalada; después abre el lanzador. Se comprueba que los archivos conservados coincidan con el código de origen. Para versiones posteriores, utiliza la actualización integrada.

## Archivos compartidos en ambas direcciones

### Ubuntu → macOS

En **Configuración → Archivos compartidos · Ubuntu → macOS**, revisa el aviso antes de activar el acceso. Las aplicaciones de Mac podrán leer, modificar y borrar archivos de tu carpeta personal y otros volúmenes accesibles, incluidas posibles carpetas sincronizadas. WSM conserva el ajuste. **Abrir en Finder** solicita abrir `~/Linux` y puede iniciar macOS. Guarda los documentos antes de desactivar el acceso. Si el estado es desconocido, inicia WSM y pulsa Refrescar datos.

### macOS → Ubuntu

Instala las dependencias opcionales si aún no las tienes:

```bash
sudo apt install rclone fuse3 openssh-client iproute2 psmisc
```

1. Arranca macOS y actualiza el catálogo desde Aplicaciones para registrar su identidad SSH. Si el perfil y los identificadores de volumen coinciden, se conserva la clave pública conocida de la versión 2.4.2, 2.4.1, 2.4.0 o 2.3.1.
2. En **Configuración → Archivos compartidos · macOS → Ubuntu**, selecciona las carpetas y deja **Solo lectura** para la primera conexión.
3. Pulsa **Conectar** y **Abrir en Archivos**. Verás `~/Mac` en Nautilus: Escritorio, Documentos, Descargas, Vídeos, Música e Imágenes, según tu selección.
4. Pulsa **Comprobar carpetas** para conocer el acceso real a cada una. Si macOS protege Escritorio, Documentos o Descargas, revisa **Ajustes del Sistema → General → Compartir → Sesión remota (Información)**. El acceso total al disco amplía los permisos de todos los usuarios remotos autorizados; no es necesario concederlo si solo utilizas las carpetas que ya funcionan. El gestor nunca lo cambia automáticamente.
5. Para modificar la selección o el modo, desconecta primero. **Lectura y escritura** requiere confirmación cada vez. Sin caché de escritura: edita una copia local y vuelve a copiarla; algunas aplicaciones no pueden editar directamente en el montaje remoto. Cierra los archivos antes de desconectar.
6. La **Conexión automática** reintenta en solo lectura mientras el gestor está abierto y macOS ya se está ejecutando. No arranca macOS. Cerrar el gestor no desmonta el volumen: desconecta antes de apagar macOS por otros medios. El botón Desconectar desactiva también la conexión automática.

Abre **Ayuda de permisos** para consultar el estado del montaje, la identidad SSH registrada, las dependencias y los pasos de configuración de macOS. La ayuda no concede permisos. Desde 2.4.2, un tiempo de espera del lanzador no se muestra como fallo si Linux confirma exactamente el montaje esperado y sus permisos. Si no aparece el montaje, consulta el registro privado en `${XDG_STATE_HOME:-$HOME/.local/state}/wsm-mantenimiento/mac-files/mount.log`.

El acceso usa SFTP con claves verificadas, puerto local de WSM y las claves públicas adicionales obtenidas mediante una sesión SSH autenticada. No utiliza `--sftp-known-hosts-file none` ni desactiva la verificación. Solo lectura limita el montaje de Ubuntu, no la cuenta SSH de macOS. La selección de carpetas filtra la vista en Nautilus; no es un aislamiento a nivel de servidor.

Si ya habías montado `~/Mac` manualmente, comprueba el origen antes de desmontarlo y cierra todos los archivos. Si es el montaje anterior de prueba:

```bash
findmnt --mountpoint "$HOME/Mac"
fusermount3 -u "$HOME/Mac"
```

No ejecutes el segundo comando para un montaje distinto. Si el ayudante FUSE 3 indica que no encuentra la entrada en /etc/mtab, vuelve a comprobar el montaje. El gestor puede probar el ayudante FUSE 2 si está disponible y sigue siendo su mismo montaje. Para un montaje manual, puede ser necesario un desmontaje normal con privilegios después de verificar exactamente el origen. No edites /etc/mtab ni fuerces el desmontaje. El gestor no se apropia de conexiones existentes, no fuerza desmontajes y no modifica otros montajes como los de nube. La carpeta `~/Mac` debe estar vacía y no ser un enlace simbólico.

Se ha demostrado manualmente la conexión SFTP y el acceso a las seis carpetas en un entorno WSM. Queda por validar el ciclo completo del nuevo gestor en un equipo real.

**Volumen ocupado (2.4.3):** si Linux indica que el dispositivo está en uso, el gestor realiza hasta tres intentos normales con pausas breves. Comprueba que sea el mismo montaje antes de reintentar y no fuerza el desmontaje ni cierra procesos. La ventana muestra hasta 24 nombres de procesos y sus PID visibles para tu usuario mediante `fuser` (paquete opcional `psmisc`), sin nombres de archivos ni líneas de comandos completas. Cierra los archivos o aplicaciones y pulsa **Reintentar**. El reintento se rechaza si el montaje ha cambiado. Si no se ven todos los procesos, puedes copiar un comando de diagnóstico con permisos de administrador; el gestor nunca ejecuta sudo. Las operaciones de la máquina virtual interrumpidas deben solicitarse de nuevo.

## Capturas

### 2.3.0 · Resumen y archivos compartidos

[![Resumen con macOS en marcha](docs/overview.webp)](docs/overview.webp)

En **Configuración**, pulsa **Abrir en Finder** para ver el volumen Linux y los accesos a las carpetas de Ubuntu.

[![Configuración con acceso de lectura y escritura activo](docs/settings.webp)](docs/settings.webp)

[![Finder con accesos al escritorio, documentos y descargas de Ubuntu](docs/finder.webp)](docs/finder.webp)

### 2.2.2 · Otras vistas

| Aplicaciones | Copias | Herramientas |
| --- | --- | --- |
| [![Aplicaciones](docs/apps.webp)](docs/apps.webp) | [![Copias](docs/backups.webp)](docs/backups.webp) | [![Herramientas](docs/tools.webp)](docs/tools.webp) |

## Uso diario

1. En **Resumen**, comprueba el estado. Guarda los documentos antes de cambiar de modo. WSM puede reiniciar macOS. El porcentaje de CPU se calcula respecto a la capacidad total del equipo.
2. En **Aplicaciones**, la lista se actualiza al entrar con Tahoe encendido. Con la máquina parada se muestra el último catálogo guardado o la lista básica. Se agrupan las utilidades y se ocultan los servicios por defecto. El indicador de apertura depende del título de la ventana.
3. **Añadir** registra la aplicación en WSM. El botón − retira el lanzador de GNOME y los accesos del escritorio con el mismo comando. **Recuperar** los devuelve si no hay conflictos. Se guardan en `~/.local/share/wsm-accesos-retirados` por defecto. WSM puede volver a generarlos. Las rutas no admitidas solo se muestran.
4. Los cambios de CPU, memoria y resolución se aplican en el siguiente arranque. WSM indica los límites disponibles. **Comparar versiones** consulta GitHub sin instalar cambios.

## Copias y recuperación

Apaga macOS y el servicio WSM desde Resumen. No abras otras aplicaciones de Mac hasta terminar. En Copias, crea una copia, espera a la verificación y conserva otra fuera del equipo. Se necesita el tamaño lógico de los archivos más 5 GiB libres. La carpeta `backups` de WSM guarda el directorio de la máquina virtual, sin configuración global, claves SSH, lanzadores ni instaladores.

**Verificar** comprueba las sumas SHA-256 de `disk.qcow2`, `opencore.qcow2`, `vm.toml` y los dos archivos OVMF, además de la estructura de ambos discos. No autentica el origen de la copia. Restaura únicamente copias propias. El intercambio requiere el mismo volumen y compatibilidad con `renameat2`. La máquina anterior se conserva en `Anterior-*`. Si aparece un error, conserva las carpetas temporales y revisa el mensaje antes de repetir.

## Diagnóstico y reversión

| Síntoma | Comprobación |
| --- | --- |
| No aparece el lanzador | Revisa el primer error del instalador. Ejecuta `gtk-launch wsm-mantenimiento-local` solo si la instalación terminó bien. |
| No se detecta WSM | Monta el disco, revisa las rutas mostradas o repite con `WSM_ROOT`. Si hay varias instalaciones, elige una explícitamente. |
| Error de volumen | Comprueba el montaje con `findmnt -T /ruta/a/WSM -o TARGET,FSTYPE,UUID`. No edites el perfil para saltarte la comprobación. |
| Catálogo incompleto | Espera al arranque y pulsa Actualizar catálogo. La conexión SSH usa la clave de WSM y guarda la primera huella en `known_hosts`. Verifica cualquier cambio inesperado. |
| Servicio desconectado | Abre **Herramientas → Biblioteca y ajustes**. Usa una única instancia local en `127.0.0.1:17421`. |
| Diferencias en Git | Revisa el historial y la compatibilidad antes de recompilar. Un cambio de código no implica que haya una nueva versión estable. |

Utiliza la reversión visual de la sección Actualizaciones. Si no arranca el gestor tras la instalación manual inicial, desconecta los archivos de macOS gestionados por esta versión, cierra el gestor y ejecuta `bash instalar.sh revertir` desde el ZIP de instalación. Este comando de recuperación restaura el lanzador previo a esa instalación y archiva su carpeta. La máquina y sus datos no se revierten.

Evita publicar registros completos, perfiles, rutas personales o capturas de otras ventanas. Consulta [Seguridad](SECURITY.md).
