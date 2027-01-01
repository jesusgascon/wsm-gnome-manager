<p align="center"><img src="docs/gestor.png" width="112" alt="Mantenimiento WSM"></p>

# Mantenimiento WSM para GNOME

[English](README.md) · [Validación](docs/VALIDATION.md#español) · [Canal estable](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json) · [Cambios](docs/cambios-es.md) · [Seguridad](SECURITY.md#español) · [Colaborar](CONTRIBUTING.md#español)

Gestiona tu máquina virtual de macOS desde GNOME. Puedes abrir aplicaciones de Mac en ventanas independientes, organizar sus lanzadores y crear copias de seguridad. La interfaz está disponible en español e inglés.

**Versión 2.9.18, proyecto experimental.** Durante el arranque puedes consultar el estado de WSM. Si una ventana aparece negra o recortada, abre **Ayuda → Comprobar ventanas**.

**Requisitos.** Necesitas [WSM para Linux](https://github.com/kekurttel/WSM/tree/linux-port) y una máquina virtual llamada `wsm-default`. El gestor se desarrolló con WSM 0.2.9 en Ubuntu con GNOME. Otras revisiones pueden cambiar las rutas y la API.

[Instalar](#instalar-y-abrir) · [Uso diario](#uso-diario) · [Experimentales](#requisitos-del-motor-experimental) · [Archivos compartidos](#archivos-compartidos-en-ambas-direcciones) · [Copias y recuperación](#copias-y-recuperación) · [Capturas](#capturas)

## 2.9.18 · Mantener la selección de Lab06

Si ya preparaste Lab06 en la 2.9.17, puedes reutilizarlo sin recompilar. Al detener el servicio, **Experimentales** conserva tu selección mientras el gestor siga abierto. Para recuperarla al abrirlo de nuevo con el mismo perfil de WSM, activa **Recordar las correcciones seleccionadas**. Puedes hacerlo incluso con Lab06 en marcha. Esta preferencia no inicia el servicio ni macOS.

Al arrancar o reiniciar desde **Resumen**, el gestor comprueba la combinación experimental activa. Si avisa de que las correcciones están pendientes, cancela y revisa **Experimentales** antes de continuar. Si se detuvo el servicio, pulsa **Activar correcciones** y espera la confirmación. Para [volver a GNOME desde pantalla completa](#ayuda-teclado-y-acerca-de), libera el teclado con **Ctrl+Alt+G** y pulsa **Alt+Tab**.

## 2.9.17 · Conservar el fondo de macOS

Con la cuarta opción activa, el observador de Lab06 deja de sustituir el fondo en ventana, pantalla completa y modo apps. macOS gestiona la imagen. Si ya se había perdido, tendrás que volver a elegirla.

1. Guarda el trabajo, desconecta `~/Mac` y apaga macOS desde **Resumen**. Evita la X del escritorio GPU. Si sigue activo un motor experimental, pulsa **Desactivar y volver al original**. Espera a **Servicio detenido**.
2. Revisa los [requisitos](#requisitos-del-motor-experimental). En **Experimentales**, pulsa **Preparar motor** solo si aún no tienes Lab06. Se conservan las compilaciones anteriores.
3. Selecciona **Conservar el fondo de macOS**. Para repetir la prueba con las cuatro correcciones (`1111`), marca también las tres primeras. Para comparar sin repintado RFB (`1011`), desactiva solo la segunda en otra sesión.
4. Pulsa **Activar correcciones** y confirma. Tras la verificación de la copia, comprueba que Lab06 está activo con la opción de fondo. En **Resumen**, arranca **En ventana** o **Pantalla completa**. Dentro de macOS, abre **Ajustes del Sistema → Fondo de pantalla** y elige una imagen estática local.

**Apagar** puede detener también el servicio. Comprueba en **Resumen** que Lab06 y Fondo están activos antes del siguiente arranque. El motor original puede volver a sustituir la imagen. Consulta la [prueba de ida y vuelta](docs/VALIDATION.md#lab06) para comprobar si se conserva.

## 2.9.16 · Resolución de arranque

En **Configuración → Resolución de arranque**, los tamaños se ordenan por ancho y después por alto. Junto a las dimensiones verás nombres como Full HD, QHD y 4K UHD. El gestor conserva los tamaños propios de tu instalación y muestra sus dimensiones si no conoce el nombre. Abrir la lista no cambia la resolución. Para aplicar otra, guarda y apaga macOS antes de volver a arrancarlo.

La resolución guardada en WSM es el tamaño inicial. [Reims adapta los modos disponibles](https://github.com/steelbrain/reims-vgpu/blob/6f5b0c81a8ef8debab47c51e31020919720f5bc6/crates/reims-vgpu/src/graphics.rs#L11-L23) a los píxeles de la ventana. Al pasar a pantalla completa pueden cambiar. Compara **Ajustes del Sistema → Pantallas** dentro de macOS antes y después. Por ejemplo, macOS puede mostrar 3360 × 1890 aunque WSM arranque a 3840 × 2160.

## 2.9.15 · Cambiar de resolución en modo apps

Si Finder o Ajustes aparecen recortados al cambiar de resolución dentro de macOS, prueba **Experimentales → Ventanas negras o recortadas**. Lab06 usa la primera opción para volver a medir la pantalla y recalcular qué parte de la imagen corresponde a cada ventana. La prueba usa tu máquina real.

1. Guarda el trabajo, desconecta `~/Mac` y apaga macOS desde **Resumen**. Si sigue activo un motor experimental, pulsa **Desactivar y volver al original**. Espera a **Servicio detenido**. Evita la X del escritorio GPU.
2. Revisa los [requisitos del motor experimental](#requisitos-del-motor-experimental). En **Experimentales**, pulsa **Preparar motor** si Lab06 está por preparar. Se conservan las compilaciones anteriores. Activa solo **Ventanas negras o recortadas** y pulsa **Activar correcciones**. El gestor verifica la última copia completa e inicia el servicio. Espera la confirmación y pulsa **Resumen → Modo apps**.
3. Comprueba que figura Lab06 con geometría activa. Abre Finder en una carpeta vacía y **Ajustes del Sistema → Pantallas** de macOS. Anota el ajuste actual y cómo volver a él. Mantén la resolución guardada en WSM y la escala de GNOME.
4. Si tienes disponibles los dos tamaños y puedes volver al inicial, prueba **3360 × 1890 → 3840 × 2160 → 3360 × 1890** en Pantallas. En cada paso pulsa **Experimentales → Comprobar ventanas**. Compara el tamaño lógico en puntos, su origen y la imagen en píxeles. Con escalado, los tamaños pueden diferir. Comprueba que se ven las barras y los bordes de ambas ventanas y que los clics seleccionan lo previsto.

En **Comprobar ventanas**, el contador de cambios lógicos registra las variaciones de tamaño después de la primera medida. Con una ida y vuelta sin pasos intermedios debería subir dos veces. El contador de avisos RFB puede quedarse igual. Las dos medidas se leen por separado, así que espera a que se estabilice la imagen antes de comparar.

Si se recorta la imagen, vuelve al ajuste anterior en Pantallas solo si ves bien el control y responde donde pulsas. Si no puedes hacerlo, evita los clics a ciegas y apaga de forma ordenada desde **Resumen**. Recupera el ajuste en el escritorio de macOS cuando sea visible. Para volver al motor original, repite el paso 1. Desactivarlo no revierte la resolución de macOS.

**Imagen que no se actualiza** pide una imagen completa solo al recibir un aviso de cambio de tamaño por RFB. Cambiar la escala de macOS puede mantener el mismo tamaño de imagen. **Ventanas duplicadas de Finder** conserva la prueba de foco de Lab04. Puedes probarlas por separado en otra sesión.

## Recuperar el foco de Finder

Si puedes mover una ventana en GNOME pero Finder deja de responder al volver a ella, prueba **Experimentales → Ventanas duplicadas de Finder**. Este tercer interruptor conserva la corrección de imagen de Lab03. Lab04 añade un intento de activar la ventana que has pulsado cuando otra de Finder tapa ese punto en macOS.

El motor puede enviar **Comando + acento grave** a macOS para cambiar de ventana. Con una distribución española o un atajo personalizado, esa combinación podría no funcionar o ejecutar otra acción. Prueba con carpetas vacías y cierra antes los menús y diálogos. No hace falta pulsar el atajo tú mismo.

1. Guarda el trabajo, desconecta `~/Mac` y apaga macOS desde **Resumen**. Si sigue activo el motor experimental, pulsa **Desactivar y volver al original**. Espera a **Servicio detenido**. Evita la X del escritorio GPU.
2. En **Experimentales**, pulsa **Preparar motor** una vez para Lab06 si aún no está preparado. Se conservan las compilaciones anteriores. Hace falta una copia completa para elegir las correcciones.
3. Para probar la geometría y Finder en Lab06 (`1010`), activa solo **Ventanas negras o recortadas** y **Ventanas duplicadas de Finder**. Con la cuarta opción apagada, WSM puede sustituir tu fondo. Mantén la resolución y la escala. Pulsa **Activar correcciones**. El gestor verifica la copia más reciente e inicia el servicio con tu perfil real. Espera la confirmación, abre **Resumen → Modo apps** y comprueba el indicador del motor.
4. Abre Finder, pulsa Ctrl+N, separa las ventanas con Super y arrastre y suelta Super. Alterna en el orden **2 → 1 → 2**. En cada cambio haz un solo clic en un hueco de la ventana y espera hasta dos segundos. El primer clic puede servir solo para activarla.
5. Con ambas ventanas abiertas, pulsa **Experimentales → Comprobar ventanas**. Compara los números de **Última selección de Finder en GNOME** y **Ventana al frente en macOS** en esa misma muestra. Si coinciden, vuelve a Finder y selecciona una carpeta con un clic nuevo. Comprueba qué ventana responde. Si todo va bien, repite con una tercera ventana.

Si los números difieren, aparece **Sin confirmar** o responde otra ventana, detén la prueba. Registra **Con fallos** en **Último resultado por combinación de Lab06** y anota qué ocurrió. Para volver al motor original, repite el paso 1.

La coincidencia de los números es una pista. Solo la prueba manual confirma que el clic llega a su destino. Una zona tapada puede conservar la imagen anterior o un fondo uniforme. El diagnóstico también indica cuántas ventanas se solapan y advierte si alguna tiene posición horizontal negativa. El recorte al salir de pantalla completa se investiga por separado.

## Requisitos del motor experimental

El gestor conserva el motor original. En un perfil nuevo sin servicio activo, las cuatro correcciones empiezan desactivadas. Con la cuarta apagada, WSM puede volver a sustituir tu fondo. En un equipo, el cambio de resolución funcionó con Lab05 y las opciones primera y tercera activadas. Falta probar la primera por separado.

Guarda tu trabajo, desconecta `~/Mac`, desactiva el arranque automático de WSM y apaga macOS y WSM. Cierra los demás clientes. Todos comparten la máquina real y el perfil.

1. **Preparar motor** descarga y verifica las [fuentes de WSM para Linux](https://github.com/kekurttel/WSM/tree/f809034e9d3e8ba63b997b84457502886d0101b6), aplica el parche en una carpeta temporal y compila un `wsmd` privado. Necesitas la misma revisión local (`f809034`), CMake 3.25+, Ninja, Git, curl, g++, pkg-config y las dependencias de desarrollo de la adaptación para Linux.
2. **Activar correcciones** verifica la última copia completa e inicia el servicio. Arranca macOS por separado desde **Resumen**. Lee la combinación de izquierda a derecha. Cada dígito corresponde a un interruptor, de arriba abajo (geometría, repintado RFB, Finder y fondo). El `1` indica una opción activada.
3. Para cambiar la combinación, desconecta `~/Mac`, apaga macOS y pulsa **Desactivar y volver al original** si sigue activo el servicio experimental. Cerrar el gestor deja el servicio en marcha. **Retirar el motor experimental** mueve Lab06 a la papelera y conserva las compilaciones anteriores.

## Cambios en 2.9.10

Si WSM solo guarda parte de los ajustes, revisa los valores anteriores, solicitados y leídos. Pulsa **Recargar desde WSM** antes de corregirlos. El gestor conserva los recursos aceptados y pide confirmación para el siguiente cambio.

## Cambios en 2.9.9

Tras actualizar WSM, comprueba la compatibilidad local en Herramientas. El gestor mantiene intactos WSM y Reims.

- Si no ves la barra lateral, pulsa **Secciones** a la izquierda de la cabecera. Los recursos están al principio de **Configuración**. Una resolución compatible ya guardada se conserva al editar solo CPU o RAM.
- En **Herramientas → Compatibilidad**, consulta el gestor, GTK, Libadwaita, el kernel, los metadatos de fuentes locales y tres respuestas de la API. «Sin comprobar» puede indicar que falta el árbol de fuentes, el servicio o un campo. Compara los binarios por separado. El diagnóstico no instala software.
- Si falta una aplicación, desactiva **Solo favoritas**, borra la búsqueda, comprueba los servicios del sistema y actualiza el catálogo con macOS listo. El escaneo por SSH, el registro de WSM y los lanzadores de GNOME son listas distintas. Si hay una aplicación en otra ruta, ábrela desde el escritorio de macOS. Una ventana con el mismo título solo es un indicio de apertura.
- **Apagar** continúa disponible si no se puede confirmar el estado. Comprueba los datos antes de cambiar de modo. Después de suspender el equipo, refresca los datos y comprueba el montaje. Si los permisos reales difieren de los solicitados, cierra archivos, desconecta y verifica la identidad antes de volver a montar.
- En **Copias**, introduce el nombre antes de pulsar **Crear**. La selección queda inactiva mientras se comprueba su identidad. El porcentaje y el tiempo restante corresponden a la fase actual. El tiempo transcurrido corresponde a toda la operación. Espera al mensaje final. Si aparece una operación pendiente, conserva las rutas indicadas, evita también el arranque desde WSM o sus accesos directos y consulta la sección de recuperación.


## Arranque y dispositivos USB

Al cambiar de modo, WSM puede reiniciar macOS. El gestor consulta el estado de la máquina y la transmisión mientras espera. Que QEMU esté activo no confirma que la sesión esté lista. Si tarda, no inicies una segunda instancia.

Si aparece **Permisos USB**, identifica el dispositivo antes de cederlo. El controlador Bluetooth de Apple 05ac:828d puede estar en uso en Linux. El gestor no instala reglas udev ni desconecta periféricos por su cuenta.

Antes de arrancar, el gestor comprueba el kernel activo para Reims vGPU (Linux 7.2 o posterior) y compara MemAvailable con la RAM configurada. Si falta RAM, cierra aplicaciones y vuelve a intentarlo. En un reinicio se comprueba la memoria después de parar la máquina. Si falta memoria, quedará apagada.

En **Configuración → iPhone, iPad y Bluetooth**, pulsa **Actualizar** con WSM activo. Usa Conectar con macOS en marcha o Desconectar para devolver el dispositivo a Linux. Confirma solo después de terminar las transferencias. WSM puede conectar automáticamente un iPhone o iPad. Para Bluetooth, ten a mano un teclado o ratón por cable. Que WSM detecte un adaptador no garantiza su compatibilidad con macOS. El gestor no cambia permisos USB ni instala controladores. Si Linux usa el Bluetooth como controlador HCI, evita cederlo a la máquina.

## Antes de instalar

Este proyecto independiente utiliza la adaptación para Linux de [WSM para Windows](https://github.com/mxhm11cr/WSM). El gestor no instala WSM ni incluye macOS.

**Licencia de macOS.** El apartado 2B(iii) de la [licencia de macOS Tahoe 26](https://www.apple.com/legal/sla/docs/macOSTahoe.pdf) permite hasta dos instancias virtuales adicionales en un ordenador de marca Apple que poseas o controles y que ya ejecute macOS. El permiso se limita a los usos indicados en ese apartado y excluye los equipos de otras marcas, incluso para uso personal.

[Software utilizado, créditos y licencias](THIRD_PARTY_NOTICES.md#español)

**Desarrollo con IA.** [@jesusgascon](https://github.com/jesusgascon) definió las funciones, probó el gestor en Ubuntu y mantiene el proyecto. Utilizó ChatGPT de OpenAI para generar y revisar código, pruebas y documentación.

## Instalar y abrir

Necesitas Python 3.12 o posterior, GTK 4 y Libadwaita 1.3 o posterior.

Para una primera instalación sin el actualizador integrado, descarga el ZIP del commit exacto indicado en el [manifiesto del canal estable de main](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json). Sustituye `<commit>` en `https://github.com/jesusgascon/wsm-gnome-manager/archive/<commit>.zip` por el identificador completo. El manifiesto se publica por separado y la copia incluida en el ZIP puede apuntar a una versión anterior. Si ya tienes la 2.5.0 o posterior, pulsa **Actualizar** en el gestor. No instales una copia arbitraria de `main` como versión estable. Cierra el gestor anterior y desconecta su montaje `~/Mac` antes de instalar.

Extrae el ZIP, abre una terminal en la carpeta que contiene `instalar.sh` y revisa el script. Instala las dependencias de Ubuntu si te faltan.

```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 \
    desktop-file-utils libgtk-3-bin openssh-client git \
    qemu-utils xdg-user-dirs util-linux procps psmisc curl unzip
```

Si WSM está en un disco externo, móntalo antes. Ejecuta lo siguiente sin `sudo`.

```bash
/usr/bin/python3 -B -m unittest -v && \
    bash instalar.sh && gtk-launch wsm-mantenimiento-local
```

La detección automática busca en tu carpeta personal y en sistemas de archivos locales compatibles montados bajo `/media`, `/run/media` y `/mnt`, hasta 10 niveles y 50.000 directorios. Omite carpetas ocultas, copias, instantáneas, enlaces simbólicos y montajes de red o nube. Comprueba el ejecutable y los archivos de la máquina activa. Si encuentra varias instalaciones, ninguna o una ruta no habitual, indica explícitamente la carpeta que contiene `runtime` y `scripts`.

```bash
WSM_ROOT="/ruta/a/WSM" bash instalar.sh
```

Busca **Mantenimiento WSM** en GNOME. En **Herramientas → Instalación WSM detectada** puedes ver y abrir la ruta seleccionada. El gestor conserva la ruta y los identificadores de volumen; no cambia de disco automáticamente. En Configuración puedes seguir el idioma de Ubuntu o elegir español o inglés. Cierra y abre el gestor para aplicar el cambio.

## Actualizaciones integradas del gestor (desde 2.5.0)

1. Pulsa **Actualizar** en la cabecera o **Herramientas → Actualizaciones del gestor**. El botón con la flecha circular **Refrescar datos** conserva la función de consultar el estado local.
   En **Configuración → Actualizaciones del gestor**, elige una comprobación cada 30 minutos, 1 hora (predeterminada), 6 horas, 24 horas o desactivada. La primera consulta automática se realiza poco después de abrir el gestor; las demás solo mientras esté abierto. Si detecta una versión nueva, la cabecera destaca **Actualizar a VERSIÓN**. No abre ventanas ni instala automáticamente. Un fallo de red se muestra como fallo de consulta, conservando el último aviso conocido. Puedes comprobar manualmente en cualquier momento.
2. Si hay una versión más reciente en el canal estable de GitHub, consulta las novedades, pulsa **Instalar** y confirma. El gestor descarga un ZIP de un commit concreto, verifica SHA-256, ejecuta las pruebas automatizadas y una prueba GTK. Prepara otra carpeta de versión y cambia el lanzador de GNOME de forma atómica únicamente después de las comprobaciones.
3. Desconecta `~/Mac` antes de actualizar o revertir, desde Configuración → Archivos compartidos · macOS → Ubuntu. La compartición Ubuntu → macOS es independiente y no necesitas cambiarla para actualizar el gestor. No se ejecuta sudo, no se actualiza WSM ni macOS y no se apaga la máquina virtual. Reinicia el gestor cuando lo indique. Si cierras el aviso tras preparar una versión, la cabecera conserva el botón **Reiniciar gestor**. Las ventanas se adaptan al tamaño lógico de la pantalla.
4. En **Reversión** selecciona una versión anterior compatible y confirma. Las carpetas anteriores se conservan; se comprueba que correspondan a la misma instalación WSM. La reversión también está disponible si GitHub no responde. Solo cambia el lanzador.
5. El canal estable confía en el repositorio oficial y HTTPS. Las sumas se publican en el mismo repositorio y no tienen firma independiente. No se instalan automáticamente commits de desarrollo.

Si vuelves a la 2.4.x, pierdes el acceso a la actualización integrada. Conserva el ZIP aprobado de la versión 2.5.x que tengas instalada. Cierra el gestor, desconecta `~/Mac` y ejecuta `bash instalar.sh reactivar` desde la copia verificada de esa misma versión; después abre el lanzador. Se comprueba que los archivos conservados coincidan con el código de origen.

Si una versión recién publicada no aparece, compara la instalada con [el manifiesto publicado](https://raw.githubusercontent.com/jesusgascon/wsm-gnome-manager/main/update.json), espera un poco y pulsa **Comprobar de nuevo**. Si GitHub no responde, se trata de un problema de consulta, no de una confirmación de que estás actualizado. No cambies manualmente el número de versión ni omitas las verificaciones. Las modificaciones exclusivas de documentación en `main` no generan una actualización del gestor: se conservan el paquete aprobado y sus sumas.

## Experiencia de escritorio (2.8.x)

- **Favoritas y acceso rápido:** pulsa la estrella de una tarjeta de Aplicaciones. La tarjeta permanece en su sitio y se actualiza la estrella de inmediato. Selecciona **Todas** o **Solo favoritas**; el control marcado indica el filtro activo. También puedes pulsar Ver favoritas desde Resumen. Las favoritas con lanzador activo se pueden abrir desde Resumen. Retirar un lanzador no elimina la favorita; recupera o registra el acceso de forma explícita desde Aplicaciones. Las preferencias se conservan por instalación WSM entre versiones del gestor.
- **Perfiles de rendimiento:** en Configuración, lee los ajustes de WSM y elige Ahorro, Equilibrado o Máximo. Se calculan CPU y RAM según la afinidad de CPU, la memoria total del equipo y los límites que informa WSM. Se procura reservar al menos 4 GiB o una cuarta parte de la memoria total, lo que sea mayor. Comprueba la memoria libre en Resumen antes de guardar. La resolución se conserva. El perfil elegido se recuerda mientras coincidan CPU y RAM; una modificación manual pasa a Personalizado. Guardar cambios solo se activa si cambian los valores o el perfil. Leer ajustes guardados solicita confirmación si hay cambios pendientes. Pulsa Guardar cambios y confirma; se aplican en el siguiente arranque de macOS. No modifican el modo de energía de Ubuntu ni la GPU.
- **Notificaciones nativas de GNOME:** el interruptor de Configuración permite activar o desactivar los avisos genéricos de copias, restauraciones, borrados, conexiones manuales y actualización/reversión del gestor. No incluyen nombres de archivos, rutas ni diagnósticos privados. Requieren el servicio de notificaciones de la sesión gráfica y, si falta, `sudo apt install libnotify-bin`. Los avisos internos del gestor siguen funcionando.
- **Asistente de archivos compartidos:** abre Configuración → Experiencia de escritorio → Abrir asistente. Comprueba WSM, dependencias, identidad SSH, conexión autenticada, la carpeta local y el montaje. Ofrece acciones según el resultado: copiar el comando de dependencias, ir al catálogo para registrar identidad, conectar en solo lectura, comprobar carpetas o desconectar de forma segura. No activa permisos de macOS, no instala paquetes, no sustituye claves ni elimina archivos. La compartición Ubuntu → macOS mantiene su confirmación independiente.
- **Pantallas amplias y 4K:** el catálogo se amplía hasta nueve columnas según el espacio disponible. Los demás apartados conservan un ancho de lectura moderado. GNOME decide el escalado HiDPI; el gestor no modifica el escalado del escritorio.

### Configuración de recursos y reinicio de macOS

El servicio de WSM debe responder para leer y guardar los recursos, pero macOS puede estar apagado. Si el servicio está desconectado, pulsa **Abrir servicio WSM** en Configuración. Se abre la biblioteca original y se respeta el ajuste de inicio automático de WSM. Guarda los cambios con macOS detenido o, si está en marcha, guárdalos y apaga/arranca de nuevo. El gestor no cambia CPU y RAM en caliente.

**Configuración aplicada parcialmente** indica que WSM aceptó la CPU y la RAM y que la última lectura muestra esos recursos con otra resolución. Si falta confirmación, verás **Configuración sin confirmar**. Compara los valores anteriores, los solicitados y la última lectura de WSM. Cada campo que no se pudo leer se marca como **Sin confirmar**. La lectura refleja ajustes guardados. La imagen y los recursos de la sesión en marcha pueden ser distintos.

Pulsa **Recargar desde WSM** o cierra el aviso y usa **Leer ajustes guardados**. La recarga solo consulta los ajustes. Si no responde el servicio, se bloquea la edición hasta que puedas leerlos de nuevo. Para corregirlos, revisa los tres valores, pulsa **Guardar cambios** y confirma. El gestor no deshace los recursos ni reinicia macOS automáticamente. Evita editar desde otro cliente a la vez. WSM guarda los recursos y la pantalla por separado y otro cliente puede escribir entre la lectura y el guardado.

En Resumen, **Reiniciar…** permite elegir el siguiente arranque: ventana, pantalla completa o modo apps. Guarda el trabajo y cierra los archivos compartidos. El gestor desmonta su propio montaje Mac sin forzarlo, solicita el apagado normal a WSM (manteniendo el servicio), verifica que la VM anterior se ha detenido y arranca el modo seleccionado. Comprueba el nuevo PID y el modo de WSM; las aplicaciones pueden seguir cargándose. Si no puede confirmar el apagado o el montaje está ocupado, no solicita otro arranque. La conexión automática de solo lectura, si estaba activada, puede reconectar tras el arranque.

**Prueba de notificaciones:** activa el interruptor y pulsa **Enviar prueba** en Configuración → Experiencia de escritorio. Comprueba el centro de notificaciones y el modo No molestar de GNOME. No modifica la máquina ni las copias.

### Ayuda, teclado y Acerca de

En **Ayuda** puedes consultar la guía local, los permisos de archivos compartidos, el asistente, el diagnóstico, el historial y los enlaces a GitHub. **Acerca de** muestra la versión instalada, la licencia MIT y los créditos. El lector integrado muestra texto local sin ejecutar HTML ni abrir enlaces automáticamente. Funciona con macOS apagado.

**Volver a GNOME sin apagar macOS.** Con el escritorio GPU enfocado, pulsa **Ctrl+Alt+G**, suelta las teclas y pulsa **Alt+Tab**. Si GNOME sigue sin responder, pulsa **Super+Esc** para restaurar sus atajos y repite **Alt+Tab**. El [atajo de WSM Linux](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/docs/LINUX.md#L25) libera el teclado y mantiene abierta la pantalla completa. Evita la X del escritorio GPU, que puede cortar la alimentación de la máquina.

**Pasar a ventana sin reiniciar** está pendiente de prueba con Reims. En GNOME, abre **Ajustes → Teclado → Ver y personalizar atajos → Ventanas**. Busca [Cambiar el modo a pantalla completa](https://github.com/GNOME/mutter/blob/main/data/50-mutter-windows.xml#L10) y asigna un atajo libre si aparece desactivado. Pruébalo con Reims enfocado después de liberar el teclado. Si no funciona, guarda tu trabajo y usa **Resumen → Reiniciar… → En ventana**. Este último paso sí reinicia macOS.

**Ayuda → Teclado y atajos** explica el permiso de GNOME/Wayland para enviar a macOS los atajos del escritorio. Super equivale a Comando en el escritorio completo y Ctrl en modo apps. Puedes revisar el permiso en **Ajustes → Aplicaciones** si aparece Reims-vGPU. El gestor no lo modifica. GNOME puede volver a preguntar si no identifica el lanzador.

## Archivos compartidos en ambas direcciones

### Ubuntu → macOS

En **Configuración → Archivos compartidos · Ubuntu → macOS**, revisa el aviso antes de activar el acceso. Las aplicaciones de Mac podrán leer, modificar y borrar archivos de tu carpeta personal y otros volúmenes accesibles, incluidas posibles carpetas sincronizadas. WSM conserva el ajuste. **Abrir en Finder** solicita abrir `~/Linux` y puede iniciar macOS. Guarda los documentos antes de desactivar el acceso. Si el estado es desconocido, inicia WSM y pulsa Refrescar datos.

### macOS → Ubuntu

Instala las dependencias opcionales si aún no las tienes:

```bash
sudo apt install rclone fuse3 openssh-client iproute2 psmisc
```

1. Arranca macOS y actualiza el catálogo desde Aplicaciones para registrar su identidad SSH. El instalador busca versiones anteriores compatibles desde la 2.3.0 con la misma raíz y los mismos identificadores de volumen. Si cambia un puerto o falla la verificación, contrasta la huella y el puerto en el equipo antes de continuar. Conserva `known_hosts`.
2. En **Configuración → Archivos compartidos · macOS → Ubuntu**, selecciona las carpetas y deja **Solo lectura** para la primera conexión.
3. Activa el interruptor **Archivos de macOS** y pulsa **Abrir en Archivos**. Verás `~/Mac` en Nautilus: Escritorio, Documentos, Descargas, Vídeos, Música e Imágenes, según tu selección.
4. Pulsa **Comprobar carpetas** para conocer el acceso real a cada una. Si macOS protege Escritorio, Documentos o Descargas, revisa **Ajustes del Sistema → General → Compartir → Sesión remota (Información)**. El acceso total al disco amplía los permisos de todos los usuarios remotos autorizados; no es necesario concederlo si solo utilizas las carpetas que ya funcionan. El gestor nunca lo cambia automáticamente.
5. Para modificar la selección o el modo, desconecta primero. **Lectura y escritura** requiere confirmación cada vez. Sin caché de escritura: edita una copia local y vuelve a copiarla; algunas aplicaciones no pueden editar directamente en el montaje remoto. Cierra los archivos antes de desconectar.
6. La **Conexión automática** reintenta en solo lectura mientras el gestor está abierto y macOS ya se está ejecutando. No arranca macOS. Cerrar el gestor no desmonta el volumen: desconecta antes de apagar macOS por otros medios. Desactivar expresamente el interruptor desactiva también la conexión automática. El interruptor refleja el montaje confirmado, no solo el estado solicitado.

Abre **Ayuda de permisos** para consultar el estado del montaje, la identidad SSH registrada, las dependencias y los pasos de configuración de macOS. La ayuda no concede permisos. Desde 2.4.2, un tiempo de espera del lanzador no se muestra como fallo si Linux confirma exactamente el montaje esperado y sus permisos. Si no aparece el montaje, consulta el registro privado en `${XDG_STATE_HOME:-$HOME/.local/state}/wsm-mantenimiento/mac-files/mount.log`.

El acceso usa SFTP con claves verificadas, puerto local de WSM y las claves públicas adicionales obtenidas mediante una sesión SSH autenticada. No utiliza `--sftp-known-hosts-file none` ni desactiva la verificación. Solo lectura limita el montaje de Ubuntu, no la cuenta SSH de macOS. La selección de carpetas filtra la vista en Nautilus; no es un aislamiento a nivel de servidor.

Si ya habías montado `~/Mac` manualmente, comprueba el origen antes de desmontarlo y cierra todos los archivos. Si es el montaje anterior de prueba:

```bash
findmnt --mountpoint "$HOME/Mac"
fusermount3 -u "$HOME/Mac"
```

No ejecutes el segundo comando para un montaje distinto. Si el ayudante FUSE 3 indica que no encuentra la entrada en /etc/mtab, vuelve a comprobar el montaje. El gestor puede probar el ayudante FUSE 2 si está disponible y sigue siendo su mismo montaje. Para un montaje manual, puede ser necesario un desmontaje normal con privilegios después de verificar exactamente el origen. No edites /etc/mtab ni fuerces el desmontaje. El gestor no se apropia de conexiones existentes, no fuerza desmontajes y no modifica otros montajes como los de nube. La carpeta `~/Mac` debe estar vacía y no ser un enlace simbólico.

Se ha demostrado manualmente la conexión SFTP y el acceso a las seis carpetas en un entorno WSM. También se comprobó la desconexión después de cerrar archivos. Antes de dar por validada tu instalación, comprueba el ciclo de conexión, escritura y desconexión con un archivo de prueba y acceso de escritura confirmado.

**Volumen ocupado (2.4.3):** si Linux indica que el dispositivo está en uso, el gestor realiza hasta tres intentos normales con pausas breves. Comprueba que sea el mismo montaje antes de reintentar y no fuerza el desmontaje ni cierra procesos. La ventana muestra hasta 24 nombres de procesos y sus PID visibles para tu usuario mediante `fuser` (paquete opcional `psmisc`), sin nombres de archivos ni líneas de comandos completas. Cierra los archivos o aplicaciones y pulsa **Reintentar**. El reintento se rechaza si el montaje ha cambiado. Si no se ven todos los procesos, puedes copiar un comando de diagnóstico con permisos de administrador; el gestor nunca ejecuta sudo. Las operaciones de la máquina virtual interrumpidas deben solicitarse de nuevo.

## Capturas

Esta galería histórica muestra la interfaz GTK4 de la 2.9.9 en el laboratorio, antes de añadir la séptima sección, **Experimentales**. La compilación de prueba aún mostraba 2.9.8. El estado de la máquina, las rutas y las respuestas del actualizador son simulados.

[![Resumen con macOS en marcha](docs/overview.webp)](docs/overview.webp)

| Aplicaciones | Configuración de recursos |
| --- | --- |
| [![Catálogo y lanzadores GNOME](docs/apps.webp)](docs/apps.webp) | [![Recursos y perfil de macOS](docs/settings.webp)](docs/settings.webp) |

| Copias de seguridad | Herramientas |
| --- | --- |
| [![Controles de copia y restauración](docs/backups.webp)](docs/backups.webp) | [![Instalación WSM detectada y herramientas](docs/tools.webp)](docs/tools.webp) |

### Ventanas pequeñas

| Menú Secciones con la barra lateral oculta | Comprobación de compatibilidad de WSM y componentes locales |
| --- | --- |
| [![Menú Secciones con la barra lateral oculta](docs/screenshots/sections.webp)](docs/screenshots/sections.webp) | [![Comprobación de compatibilidad de WSM y componentes locales](docs/screenshots/compatibility.webp)](docs/screenshots/compatibility.webp) |

[Ver las ocho capturas de ventanas pequeñas, incluidas las de modo oscuro y alto contraste](docs/screenshots/README.md)

### Actualización integrada en el laboratorio

| Versión simulada disponible | Versión actual y reversión |
| --- | --- |
| [![Actualización disponible y novedades](docs/updates-available.webp)](docs/updates-available.webp) | [![Gestor actualizado y selector de reversión](docs/updates-current.webp)](docs/updates-current.webp) |

### Finder (ejemplo anterior de la 2.3.0)

[![Finder con accesos al escritorio, documentos y descargas de Ubuntu](docs/finder.webp)](docs/finder.webp)

## Uso diario

1. En **Resumen**, comprueba el estado. Guarda los documentos antes de cambiar de modo. WSM puede reiniciar macOS. El porcentaje de CPU se calcula respecto a la capacidad total del equipo.
2. En **Aplicaciones**, la lista se actualiza al entrar con Tahoe encendido. Con la máquina parada se muestra el último catálogo guardado o la lista básica. Se agrupan las utilidades y se ocultan los servicios por defecto. El indicador de apertura depende del título de la ventana.
3. **Añadir** registra la aplicación en WSM. El botón − retira el lanzador de GNOME y los accesos del escritorio con el mismo comando. **Recuperar** los devuelve si no hay conflictos. Se guardan en `~/.local/share/wsm-accesos-retirados` por defecto. WSM puede volver a generarlos. Las rutas no admitidas solo se muestran.
4. Los cambios de CPU, memoria y resolución se aplican en el siguiente arranque. WSM indica los límites disponibles. **Comparar versiones** consulta las revisiones de WSM y Reims vGPU en GitHub sin instalar cambios. **Actualizar** instala únicamente nuevas versiones de nuestro gestor previa confirmación; **Refrescar datos** vuelve a consultar el estado local.

## Copias y recuperación

En Resumen y Copias puedes copiar las rutas completas. El botón de carpeta de la copia seleccionada abre solo esa copia. El de Directorio de copias abre la carpeta general.

En Resumen, los puntos suspensivos indican una solicitud en curso. El gestor solo marca Modo apps con ✓ cuando coinciden el PID de QEMU, el estado listo y los indicadores de WSM. «Escritorio GPU» identifica el modo comunicado. La preferencia guardada de ventana o pantalla completa no permite saber qué se ve en ese momento.

Los accesos externos y las órdenes directas de WSM evitan los bloqueos del gestor. No los uses durante el mantenimiento ni con una restauración pendiente.

**Mover directorio de copias.** Apaga macOS y WSM y desconecta los archivos de macOS. Pulsa el lápiz en Resumen o Copias y selecciona una carpeta propia, sin escritura compartida, fuera de WSM en el mismo volumen. El gestor verifica la última copia y mueve todo `backups`, incluidos los archivos auxiliares, sin fusionar carpetas. Guarda la ruta por perfil. Para volver, elige la raíz de WSM antes de instalar una versión anterior. Si falta la carpeta, comprueba el montaje y reinicia el gestor. La VM y el disco mantienen su ubicación.

Resumen distingue la ruta de la máquina activa (`runtime/reims-ctl/vms/wsm-default`), su disco `disk.qcow2` y la carpeta `backups`. Restaurar conserva la copia elegida, intercambia la máquina activa y guarda la sustituida en `Anterior-fecha-hora`. Verifica esta última antes de confiar en ella como copia independiente. Durante las operaciones aparece un panel de progreso con el nombre de la operación, la fase, la barra y dos tiempos separados. El tiempo transcurrido corresponde a toda la operación; el porcentaje y la estimación corresponden a la fase medible (SHA-256 de cada archivo, conversión y comparación QEMU), no al total. Se mantiene la animación cuando GNU cp o QEMU no informan del progreso. Durante la copia se muestra también la asignación física observada en el QCOW2 de destino, sin convertirla en un porcentaje. Si no hay datos suficientes, el tiempo restante aparece como «Sin estimación».

Apaga macOS y el servicio WSM desde Resumen. No abras otras aplicaciones de Mac hasta terminar. En Copias, crea una copia, espera a la verificación y conserva otra fuera del equipo. Se necesita el tamaño lógico de los archivos más 5 GiB libres. Las copias nuevas creadas por el gestor guardan en el directorio `backups` configurado el directorio de la máquina virtual, sin incluir la configuración global, claves SSH, lanzadores ni instaladores. Las copias manuales antiguas pueden incluir archivos auxiliares de configuración.

**Verificar** comprueba las sumas SHA-256 de `disk.qcow2`, `opencore.qcow2`, `vm.toml` y los dos archivos OVMF, además de la estructura de ambos discos. No autentica el origen de la copia. Restaura únicamente copias propias. El intercambio requiere el mismo volumen y compatibilidad con `renameat2`. La máquina anterior se conserva en `Anterior-*`. Si aparece un error, conserva las carpetas temporales y revisa el mensaje antes de repetir.

### Cambios en 2.9.8

El gestor admite los dos nombres de licencia OVMF de la tabla de inventario. Conserva ambos archivos en su ubicación original.

En **Copias**, un destino vacío permite crear la primera copia. Si no se puede leer el destino, revisa el montaje y la ubicación antes de refrescar. Una advertencia de elementos incompletos puede coexistir con copias seleccionables. La lista comprueba la estructura y el manifiesto. Usa **Verificar** para contrastar las cinco sumas y los dos discos. Si cambia la selección, vuelve a comprobar la ruta completa antes de confirmar.

Si aparece una carpeta `.compactando-*` o un archivo `.compactando-*.original`, mantén WSM y macOS apagados. Conserva por separado la máquina y todos esos elementos. El disco original puede estar dentro de la carpeta o en el archivo contiguo, incluso si la carpeta ya no existe. Comprueba los discos con `qemu-img check` sin reparación y compara el contenido y la capacidad virtual con la referencia adecuada. Si no se puede determinar el estado, pide revisión antes de mover nada. El gestor no limpia una compactación pendiente de otra sesión. Tampoco inicies WSM por fuera del gestor.

**Copiar resumen** evita incluir el texto completo de `wsm doctor`. Revisa cualquier detalle local antes de compartirlo. La conexión de archivos usa SFTP mediante rclone y FUSE. El gestor ignora las opciones `RCLONE_*` del entorno y mantiene la confirmación de escritura manual.

### Integridad de las copias · 2.9.7

Selecciona una copia en la lista y revisa las rutas de origen y destino. Al refrescar, verificar o crear otra copia, el gestor conserva la selección si coinciden la ruta y el inventario. Restaurar también conserva la copia elegida. Si se elimina, desaparece o cambia, hay que volver a elegir. Nunca se autoriza otra copia por ocupar el mismo puesto en la lista.

Para copiar o restaurar, cierra WSM, macOS y los programas que tengan abiertos los discos o la configuración. Necesitas GNU cp, `fuser` (psmisc), un mismo montaje local identificable, espacio libre para los cinco tamaños lógicos más 5 GiB y, para restaurar, intercambio atómico de directorios. No abras WSM desde otra herramienta mientras trabaja el gestor. Si falla la comprobación de uso, no intentes saltarla.

**Inventario admitido**

| Ubicación | Contenido |
|---|---|
| Raíz de la copia | `SHA256SUMS` y `wsm-default/` obligatorios. Se reconocen también `config/` con directorios y archivos regulares, `kernel.txt` y `version-wsm.txt`. |
| `wsm-default/` · archivos que se activan | Solo `disk.qcow2`, `opencore.qcow2`, `vm.toml`, `OVMF_CODE.fd` y `OVMF_VARS.fd`. Cada uno debe figurar una sola vez en las cinco entradas SHA-256. Los dos discos deben ser QCOW2 independientes. |
| `wsm-default/` · auxiliares que permanecen en origen | `OVMF-License.txt`, `OVMF-OvmfPkg-License.txt`, `wsm-profile`, `wsm-welcome-restart`, `qemu.log`, `qemu.pid.stale-` seguido de dígitos, `snapshots/` vacío y `logs/` según la fila siguiente. Un `qemu.pid` regular solo se tolera en la copia almacenada. Nunca retires el de la máquina activa para forzar una operación. |
| `wsm-default/logs/` | Vacío o con `qemu.log`, `serial.log` y sus rotaciones `qemu.1.log` a `qemu.4.log` y `serial.1.log` a `serial.4.log`. |

Los archivos de la máquina deben ser regulares, propios y sin enlaces. Los directorios han de ser reales. Se rechazan archivos especiales, montajes internos, enlaces duros o simbólicos, elementos desconocidos e instantáneas con contenido. El perfil de referencia de WSM para Linux regenera `wsm-profile` y puede volver a configurar NVMe. Antes de restaurar, confirma que `vm.toml` usa los discos previstos. Las máquinas con discos de trabajo o imágenes adicionales, instalaciones en curso y configuraciones con dependencias externas requieren revisión específica.

Las copias de 2.9.6 con este diseño siguen siendo válidas. Puedes verificar y restaurar carpetas directas visibles de `backups` con nombres imprimibles, incluso si se renombraron sin fecha. Para eliminar una copia se conserva la exigencia de nombres con sufijo `-AAAAMMDD-HHMMSS` tanto para la elegida como para la copia alternativa que la protege. La indicación de recuperación se reserva al patrón exacto `Anterior-AAAAMMDD-HHMMSS`. El nombre no demuestra el origen.

La tarjeta muestra **Verificación final antes del intercambio**. El porcentaje mide los bytes leídos de los cinco archivos y el tiempo transcurrido abarca la operación completa. El tiempo restante se estima para esa fase una vez transcurridos dos segundos y leído al menos el 5 %. Alcanzar el 100 % de la lectura deja pendientes los controles finales y el intercambio. Espera al resultado del gestor.

### Recuperación de una restauración interrumpida

Una restauración pendiente bloquea el arranque en ventana, pantalla completa y apps, el reinicio y las aperturas desde el gestor mediante favoritos, catálogo, alta de aplicaciones, Finder, biblioteca y web local. Apagar y Diagnóstico siguen disponibles. **No uses WSM directamente, accesos externos, scripts ni sesiones web ya abiertas** mientras exista una advertencia. El gestor carece de control sobre esos arranques.

1. **Mantén apagados macOS y WSM.** No borres, mezcles ni sobrescribas directorios. Conserva el mensaje y las rutas localmente. Comprueba el montaje y el UUID del volumen. Antes de intervenir, conserva una copia independiente de todos los estados disponibles.
2. Identifica la carpeta activa, la copia elegida y las carpetas ocultas de preparación. En la versión 2.9.7, el número de `.restaurar-<inodo anterior>-<aleatorio>` identifica el directorio de la máquina anterior en ese volumen. Compara los números de dispositivo e inodo con `stat -c '%d %i %n' -- RUTA` sobre cada directorio de máquina. El nombre por sí solo no prueba el resultado.
3. Si ese inodo sigue en la ruta activa, la preparación puede estar incompleta. Si está en `.restaurar-*/wsm-default` o en `Anterior-*/wsm-default`, el intercambio pudo completarse. El `SHA256SUMS` nuevo de esa carpeta de recuperación corresponde a la máquina **anterior**. Contrasta el otro conjunto con el manifiesto original de la copia seleccionada. No uses un manifiesto incompleto ni de origen desconocido.
4. Comprueba por separado las cinco sumas y ambos discos con `qemu-img check -f qcow2` sin reparación. No utilices un directorio `.parcial-*` como única copia de confianza. Si la identidad es dudosa, falta un archivo, las sumas discrepan o hubo un error de sincronización, detente y solicita revisión técnica antes de arrancar o mover nada.
5. Solo tras confirmar ambos estados, un mantenedor puede archivar fuera de la carpeta de copias una preparación previa al intercambio o terminar de guardar la máquina anterior con un nombre `Anterior-AAAAMMDD-HHMMSS` libre, en el mismo volumen y sin reemplazar nada. Verifica de nuevo antes de arrancar. La aplicación bloquea las operaciones de mantenimiento con una restauración pendiente y nunca reanuda ni limpia automáticamente una operación de otra sesión.
6. Antes de guardar la anterior se crea el directorio vacío `.pendiente-Anterior-AAAAMMDD-HHMMSS`. Si aparece, inspecciona el `Anterior-*` del mismo sufijo y cualquier `.restaurar-*`. La marca puede coexistir con cualquiera de ellos. El gestor la retira en la operación normal solo tras confirmar ambas máquinas y sincronizar el resultado. Si persiste tras una interrupción, un mantenedor debe resolver la causa, verificar los conjuntos y archivar la marca fuera de `backups` junto a las evidencias. No la borres para forzar un arranque.

**Carpetas de 2.9.6.** El esquema anterior no codificaba el inodo. Podía dejar solo `SHA256SUMS` en la carpeta temporal tras un éxito. El gestor conserva ese resto sin bloquear el mantenimiento cuando reconoce el sufijo antiguo de ocho caracteres y un manifiesto regular con las cinco entradas válidas. Las carpetas ambiguas requieren revisión. Si además hay una máquina, comprueba también la carpeta `Anterior-*` de la misma intervención. En 2.9.6 sus sumas podían estar separadas de los archivos anteriores.

### Eliminar una copia (desde 2.5.2)

1. Apaga macOS y el servicio WSM desde Resumen. No abras otras aplicaciones de Mac ni manipules las copias con otra herramienta durante el proceso.
2. En **Copias**, selecciona la copia que quieres eliminar; comprueba el nombre, fecha y tamaño.
3. Pulsa **Eliminar…** y confirma **Eliminar definitivamente**. El gestor verifica otra copia completa (cinco sumas SHA-256 y ambos discos QCOW2) antes de borrar la seleccionada. No se puede deshacer.
4. Si no queda otra copia verificada, si la máquina tiene discos dependientes, o si cambian las copias o el volumen durante la comprobación, se rechaza el borrado. Se admiten directorios completos directamente bajo `backups` del volumen original, sin enlaces ni montajes internos. Desde la 2.5.3 también se admiten los elementos auxiliares de las copias antiguas: `config/`, `kernel.txt` y `version-wsm.txt`. Se elimina la carpeta seleccionada completa, incluidos sus auxiliares; no la configuración activa de WSM. Se rechazan otros elementos de primer nivel no reconocidos y las copias que no sean de una máquina completa.
5. La lista se actualiza al terminar. Si falla el borrado después de aislar la copia, revisa la carpeta oculta `.eliminando-*` indicada en el mensaje. No se elimina ninguna otra copia.

Conserva una copia independiente en otro dispositivo. Nunca elimines a mano la carpeta de la máquina activa.

## Archivos locales y configuración

Rutas por defecto (las carpetas XDG pueden variar según el usuario):

| Archivo o carpeta | Función |
| --- | --- |
| `~/.local/share/wsm-gtk-<versión>/` | Instalación de cada versión, independiente de la máquina virtual. |
| `equipo.json`, dentro de cada versión | Ruta de WSM e identificadores de volumen. No compartir ni editar para saltarse controles. |
| `known_hosts`, dentro de cada versión | Identidad SSH conocida del invitado. No borrar para aceptar cambios inesperados. |
| `${XDG_DATA_HOME:-$HOME/.local/share}/applications/wsm-mantenimiento-local.desktop` | Lanzador activo de GNOME. |
| `${XDG_CONFIG_HOME:-$HOME/.config}/wsm-mantenimiento/language` | Preferencia de idioma: auto, es o en. |
| `${XDG_STATE_HOME:-$HOME/.local/state}/wsm-mantenimiento/mac-files/` | Preferencias, estado de montaje y registro SFTP; no modificar mientras el gestor esté abierto. |
| `${XDG_CONFIG_HOME:-$HOME/.config}/wsm-mantenimiento/escritorio-<id>.json` | Preferencias de escritorio por perfil, incluida la selección opcional de Lab06. |
| `~/.local/share/wsm-experiments/f809034-lab06/` | Motor privado en `motor/` y último resultado registrado por combinación en `result-*`. Los resultados son comunes a los perfiles de WSM del mismo usuario de Linux. |
| `~/Mac` | Punto de montaje de macOS en Ubuntu, separado de `~/Linux` dentro del invitado. |

Para consultar sin modificar el montaje: `findmnt --mountpoint "$HOME/Mac"`. No elimines carpetas de versiones anteriores mientras las necesites para revertir.

## Diagnóstico y reversión

| Síntoma | Comprobación |
| --- | --- |
| No aparece el lanzador | Revisa el primer error del instalador. Ejecuta `gtk-launch wsm-mantenimiento-local` solo si la instalación terminó bien. |
| No se detecta WSM | Monta el disco, revisa las rutas mostradas o repite con `WSM_ROOT`. Si hay varias instalaciones, elige una explícitamente. |
| Error de volumen | Comprueba el montaje con `findmnt -T /ruta/a/WSM -o TARGET,FSTYPE,UUID`. No edites el perfil para saltarte la comprobación. |
| Catálogo incompleto | Espera al arranque y pulsa Actualizar catálogo. La conexión SSH usa la clave de WSM y guarda la primera huella en `known_hosts`. Verifica cualquier cambio inesperado. |
| Servicio desconectado | Abre **Herramientas → Biblioteca y ajustes**. Usa una única instancia local en `127.0.0.1:17421`. |
| Diferencias en Git | Revisa el historial y la compatibilidad antes de recompilar. Un cambio de código no implica que haya una nueva versión estable. |
| No aparece una nueva versión | Consulta el manifiesto estable y pulsa Comprobar de nuevo tras esperar brevemente. Distingue un fallo de red de una versión ya instalada. |
| Falla una comprobación de actualización | Conserva la versión actual. No omitas SHA-256 ni la prueba gráfica. Revisa los detalles antes de reintentar; si el error menciona el lanzador, verifica a qué carpeta apunta antes de abrirlo. |
| `~/Mac` ocupado | Cierra los archivos, las ventanas de Nautilus y las terminales situadas dentro del montaje; usa Reintentar. No fuerces el desmontaje. |
| Permisos de Escritorio, Documentos o Descargas | Usa Comprobar carpetas y Ayuda de permisos. No concedas acceso total al disco a usuarios remotos si no es necesario. |
| El lanzador se ha modificado | Conserva tus cambios y revisa el lanzador; la actualización no lo sobrescribe si no coincide con la instalación esperada. |

Utiliza la reversión visual de la sección Actualizaciones. Si no arranca el gestor tras la instalación manual inicial, desconecta los archivos de macOS gestionados por esta versión, cierra el gestor y ejecuta `bash instalar.sh revertir` desde el ZIP de instalación. Este comando de recuperación restaura el lanzador previo a esa instalación y archiva su carpeta. La máquina y sus datos no se revierten.

Si otra aplicación edita el lanzador durante el cambio, la operación puede interrumpirse. Conserva los archivos indicados, incluidos los ocultos `.wsm-launcher-*`, y comprueba el destino del acceso en `applications` y la carpeta de cada versión antes de reintentar. No borres versiones ni temporales para forzar la reversión. Se necesita un sistema de archivos compatible con las operaciones de intercambio y renombrado sin reemplazo de Linux.

Evita publicar registros completos, perfiles, rutas personales o capturas de otras ventanas. Consulta [Seguridad](SECURITY.md).


### Compactación del disco QCOW2

1. Desconecta `~/Mac` y apaga macOS y el servicio WSM desde Resumen. No abras WSM ni otras aplicaciones de Mac durante el proceso.
2. En **Copias**, crea una copia completa reciente y selecciona esa copia.
3. En **Mantenimiento del disco**, pulsa **Analizar disco**. Consulta la capacidad virtual, espacio físico asignado al archivo, espacio libre y margen temporal recomendado.
4. Si hay espacio suficiente, pulsa **Compactar…** y confirma. Se verifica la copia de seguridad, se comprueba el disco, se convierte a una imagen temporal dispersa y se compara su contenido con el original. Solo se intercambia de forma atómica si el nuevo disco es válido y ocupa menos. No se modifican las instantáneas ni el tamaño virtual.
5. Comprueba el resultado e inicia macOS normalmente. Si hay una interrupción o aviso de recuperación, no borres ninguna entrada oculta `.compactando-*` ni arranques macOS hasta revisar el disco activo y el disco conservado.

Se exige un sistema de archivos Linux local compatible, sin montajes internos,
sin enlaces y con espacio temporal más 2 GiB. Se comprueba que macOS y WSM están
detenidos y que ningún proceso visible tiene abierto el disco. No se usa sudo.
Se utiliza el qemu-img de WSM o el del sistema, y fuser (psmisc). El gestor
bloquea sus operaciones simultáneas de copia, restauración y borrado. No
inicies la VM desde otra herramienta mientras se compacta.

No todos los bloques borrados en APFS contienen ceros; por tanto no se
garantiza una reducción concreta. La cifra recuperada es la diferencia en
bloques asignados al archivo; en sistemas CoW con instantáneas puede no
corresponder exactamente al espacio libre del volumen. No se limpia ni
se rellena con ceros el invitado.

### Ampliar o reducir capacidad virtual (pendiente)

La compactación no cambia la capacidad disponible en macOS. Ampliar requiere
redimensionar el QCOW2 apagado y después identificar y ampliar con seguridad
la partición GPT y el contenedor APFS. Reducir exige primero reducir APFS y
la partición, comprobar los límites y solo después reducir la imagen. Se
preparará un asistente independiente tras validar estos pasos en un disco
de pruebas; no se ofrece aún un botón que ejecute el redimensionamiento.

### Fondo de escritorio al cambiar de modo

El [observador de ventanas de WSM Linux](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp#L113-L129) puede aplicar el fondo oscuro `~/Library/Application Support/WSM/backdrop.png` cada vez que se inicia, incluso en pleno uso del escritorio. Si borras la imagen, WSM la vuelve a crear. La [cuarta opción de Lab06](#2917--conservar-el-fondo-de-macos) omite ese paso también en modo apps para evitar que el observador sustituya tu elección al cambiar de modo. Prueba los menús, las esquinas y las transparencias con una imagen sin datos privados. Queda por comprobar el comportamiento de los fondos dinámicos y de varios espacios de macOS.

### Ventanas negras, blancas o recortadas en modo apps

En **Ayuda** y **Configuración** puedes usar **Comprobar ventanas** y la **Guía de recuperación**. La consulta es de solo lectura y la guía no guarda ajustes ni reinicia. Un observador conectado, los fotogramas acumulados y el estado de macOS no acreditan una imagen utilizable. Las dimensiones de Finder están en puntos. La escala de ventanas de WSM es independiente de la de GNOME. Un montaje SFTP correcto tampoco verifica Finder.

1. Prueba Super y arrastre desde el interior. Compara Finder y Calculadora. Guarda el trabajo y termina las transferencias antes de cambiar de modo, pues puede reiniciarse macOS. Compara con el escritorio en ventana manteniendo la misma escala de GNOME. **Evita la X del escritorio GPU**. Puede cortar la alimentación de la máquina. Apaga desde macOS o el gestor.
2. Anota el ajuste de WSM y la resolución efectiva en macOS. Si ya funciona a 1920×1080, conserva ese ajuste. Para probarlo, pulsa **Seleccionar 1080p** en Configuración. Revisa también CPU y memoria. Solo **Guardar cambios** envía los ajustes. Apaga por completo macOS y WSM de forma ordenada antes de volver al modo apps. Para revertir, guarda el ajuste anterior y repite el apagado.
3. Tras arrancar con ese ajuste y verificar imagen, clics y arrastre en modo apps, pulsa **Confirmar imagen**. El gestor recuerda tu confirmación por instalación. La resolución leída de WSM puede estar pendiente. El recordatorio no controla WSM y puede perderse si vuelves a guardar preferencias con 2.9.9.

El [recorte de WSM](https://github.com/kekurttel/WSM/blob/f809034e9d3e8ba63b997b84457502886d0101b6/src/wsm-runtime/src/window_streamer.cpp) depende de la geometría comunicada por el invitado y del framebuffer. La prueba de Lab05 con geometría y Finder no permite atribuir el resultado a una sola opción.
