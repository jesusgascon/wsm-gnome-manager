# Historial de cambios

Cada entrada describe lo que se sabía al publicar esa versión. Puedes ampliar la información en el [historial técnico en inglés](../CHANGELOG.md) y consultar los [resultados posteriores](VALIDATION.md#español). Revisa el [manifiesto estable](https://github.com/jesusgascon/wsm-gnome-manager/blob/main/update.json) para saber qué versión ofrece el actualizador.

## 2.9.18 · Lab06 al reiniciar

Experimentales conserva la selección mientras el gestor siga abierto, incluso si se detiene el servicio o falla una consulta. Puedes marcar **Recordar las correcciones seleccionadas** con Lab06 en marcha. Si se ha detenido el servicio, vuelve a activar las correcciones antes de arrancar macOS.

Resumen avisa si hay correcciones pendientes y comprueba el motor experimental y su combinación al arrancar y reiniciar. Ayuda explica cómo volver a GNOME sin apagar macOS. Puedes reutilizar la compilación de Lab06 de la 2.9.17.

## 2.9.17 · Fondo de macOS y selección de correcciones

Prepara Lab06 una vez desde **Experimentales**. **Conservar el fondo de macOS** evita que el observador de ventanas sustituya el fondo en cualquiera de los modos. Si WSM ya lo cambió, vuelve a elegirlo en macOS después de activar la corrección.

**Recordar las correcciones seleccionadas** permite recuperar la posición de los cuatro interruptores para este perfil de WSM. Si se detiene el servicio, debes volver a activar las correcciones. Se conserva Lab05 para poder volver a la 2.9.16.

## 2.9.16 · Resolución de arranque

El selector ordena las 12 resoluciones por ancho y alto, muestra sus nombres y coloca los tamaños adicionales del perfil en su posición. Conserva el valor de WSM y el acceso a 1080p. Lab05 mantiene los tres interruptores independientes y se puede reutilizar la compilación de la 2.9.15.

## 2.9.15 · Cambio de resolución en modo apps

Lab05 actualiza **Ventanas negras o recortadas**. Consulta el tamaño lógico de la pantalla en Core Graphics, con AppKit como alternativa, y descarta los recortes guardados si cambian las dimensiones lógicas o las de la imagen. **Comprobar ventanas** muestra las medidas y su origen cuando están disponibles.

El repintado RFB y el foco de Finder conservan sus propios interruptores. Queda pendiente probar en un equipo real el cambio a 4K desde Pantallas de macOS con las aplicaciones abiertas.

## 2.9.14 · Foco de Finder en modo apps

Lab04 amplía la opción **Ventanas duplicadas de Finder**. Al pulsar una zona tapada puede intentar cambiar de ventana en macOS con Comando + acento grave. El motor descarta el clic interceptado. El resultado depende de la distribución del teclado y de los atajos personalizados. Usa carpetas vacías para probarlo.

**Comprobar ventanas** compara la última selección de Finder en GNOME con la ventana de Finder al frente en macOS, mediante números de esa muestra. El gestor puede identificar y detener Lab02 y Lab03. Sus resultados se conservan por separado. Queda pendiente la validación física de Lab04.

## 2.9.13 · Ventanas duplicadas de Finder

El tercer interruptor de **Experimentales** intenta que la segunda ventana de Finder deje de verse también dentro de la primera. Solo actúa en ventanas principales de Finder. Puede quedar una zona con la última imagen disponible o con un fondo uniforme mientras macOS la mantiene tapada. La salida de pantalla completa se investiga por separado.

Los tres interruptores están siempre visibles. Durante la sesión muestran qué correcciones están activas. **Comprobar ventanas** cuenta las ventanas que se solapan en macOS y avisa si alguna empieza a la izquierda de la pantalla. Son pistas para el diagnóstico.

## 2.9.12 · Pruebas guiadas de ventanas

En **Experimentales**, consulta el motor activo y despliega los requisitos. Sigue el paso indicado. Si el motor ya está preparado, no se recompila. Selecciona primero **Ventanas negras o recortadas** para probar la geometría. **Imagen que no se actualiza** prueba el repintado RFB. Los interruptores solo seleccionan la próxima sesión.

## 2.9.11 · Experimentales

El gestor conserva el motor original. Los dos interruptores empiezan desactivados. La geometría dinámica vuelve a consultar las dimensiones de macOS. El repintado RFB pide una imagen completa al cambiar el tamaño. Falta validar ambos en equipos reales.

## 2.9.10 · Arranque, diagnóstico de ventanas y ajustes

- Consulta el estado del arranque. Si el proceso sigue activo al agotarse la espera, el gestor evita que se duplique la operación.
- Comprueba las ventanas y recuerda la resolución que hayas confirmado. La guía ofrece pasos manuales si una aplicación aparece en negro o recortada. El fallo gráfico de WSM puede repetirse.
- Consulta si Linux usa el Bluetooth y por qué algunas copias quedan excluidas. Se mejora la ayuda local y la traducción del diagnóstico.
- Si WSM guarda solo parte de los cambios, compara los valores y recarga antes de corregirlos. El gestor ya no revierte la CPU y la memoria automáticamente.
- Se comprueba la identidad del lanzador al instalar y se protegen las ediciones durante la actualización y la reversión. Se refuerzan las comprobaciones de preferencias, montajes y copias.

## 2.9.9 · Interfaz y compatibilidad
- La navegación y los diálogos se adaptan a ventanas pequeñas y texto grande. Los ajustes de CPU y memoria aparecen al principio.
- El gestor distingue pausas, transiciones y estados sin confirmar. Herramientas permite consultar la compatibilidad con WSM.
- El catálogo filtra las tarjetas existentes y aísla los accesos dañados.
- La selección de copias se comprueba en segundo plano. Se refuerzan la identidad SSH, los permisos de montaje y el bloqueo de actualizaciones.

## 2.9.8 · Discos y copias
- Se comprueba el disco compactado antes de intercambiarlo y se conserva el original en caso de duda.
- Se reconocen las licencias OVMF y se avisa de las copias incompletas.
- Se mejoran los favoritos, el cierre con ajustes pendientes y la reversión del gestor.

## 2.9.7 · Restauración
El gestor comprueba los discos en uso y la integridad de la copia antes del intercambio. Si queda una restauración pendiente, bloquea el arranque y permite consultar el diagnóstico.

## 2.9.6 · Arranque y USB
Se comprueban el kernel y la memoria disponible. Configuración permite consultar y asignar dispositivos USB mediante WSM.

## 2.9.0 a 2.9.5 · Mantenimiento
Se incorporan la compactación, la ayuda local mejorada, las ubicaciones de la máquina y las copias, y el progreso por fases.

## 2.8.0 a 2.8.2 · Escritorio
Se mejoran los filtros, el reinicio de macOS, las notificaciones y el acceso a la ayuda y las actualizaciones.

## 2.5.0 a 2.5.3 · Actualizaciones y copias
Se integran las actualizaciones y la reversión del gestor, la eliminación protegida y la compatibilidad con copias anteriores.

## 2.4.0 a 2.4.3 · Archivos compartidos
Se añade el acceso en ambas direcciones, con ayuda de permisos y avisos cuando el volumen está ocupado.

## 2.2.3 a 2.3.1 · Primeras versiones públicas
Se incorporan la compartición de archivos y la detección de instalaciones en distintas ubicaciones.
