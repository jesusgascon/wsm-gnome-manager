# Trabajo con varios equipos: casa, oficina, Codex
Una sola fuente de verdad para código/documentación: GitHub. Separar el proyecto personal de la infraestructura empresarial y verificar que se permite instalar Codex y software personal en el equipo de oficina. No dar acceso a datos/red/cuentas laborales por comodidad. La prueba local de este proyecto no requiere acceso a la LAN de la empresa.

| Ubicación | Uso | Qué conservar |
|---|---|---|
| GitHub | Historial, ramas, PR, CI, código, documentación y canal estable | Fuentes públicas revisadas, AGENTS.md, tests, decisiones |
| Codex Cloud (si disponible/autoriza repo) | Desarrollo, bugs, pruebas aisladas y revisión | Entorno reproducible de Ubuntu, sin credenciales o discos reales |
| Ubuntu casa | Checkout de desarrollo + gestor instalado de forma separada y VM propia | Perfil de equipo, preferencias, claves, runtime y backups locales |
| Ubuntu oficina | Checkout separado + instalación de pruebas si autorizada | Otra configuración y VM independiente; nunca secretos del trabajo |
| Proyecto privado ChatGPT | Conversaciones, prioridades, contexto y decisiones | Resumen, enlaces al repo y documentos de continuidad |
| ZIP fechado | Respaldo portable del código y traspaso | Instantánea de corte, no fuente de verdad de desarrollo |

## Flujo diario local (con Git autenticado para escritura)
- En equipo A: git status; git switch main; git pull --ff-only origin main (si limpio); git switch -c fix/tema-concreto. Hacer cambios y tests, revisar git diff. Commit selectivo, después git push -u origin fix/tema-concreto si autorizado. Abrir PR/revisar CI. Cambiar al otro equipo continuando la misma rama remota, no mergear copias con USB.
- Equipo B: git fetch origin; git switch --track origin/fix/tema-concreto (si no existe local) o git switch fix/tema-concreto; git pull --ff-only (si está limpio y seguimiento configurado). Si hay cambios locales no guardados o divergencia, detenerse y revisar antes de cambiar. No git reset --hard/force push para resolver conflictos.
- Tras aprobar PR, volver a main y actualizar. Cerrar una tarea con estado reproducible. Una rama por tarea; no lanzar dos agentes simultáneos sobre los mismos archivos/branch sin coordinación.
- En Codex Cloud seleccionar repo y rama y un entorno reutilizable con dependencias de CI; usar PR para recuperar cambios. No confiar en que el filesystem o historial del chat de un agente sea una copia compartida entre PCs. Versionar avances útiles.
- En Codex CLI abrir el directorio Git. El AGENTS.md del repo contiene instrucciones duraderas; reiniciar sesión al cambiarlo. Permisos mínimos, sin acceso root. El Project de ChatGPT no sustituye al checkout Git; mantener fuentes de contexto pequeñas.

## Límites de sincronización
Dejar fuera de Git y de carpetas sincronizadas `runtime/`, `backups/`, `*.qcow2`, `*.img`, firmware y estado mutable, `vm.toml`, el valor de `WSM_ROOT`, `equipo.json`, `known_hosts`, claves privadas, tokens, logs personales, preferencias, catálogos privados o montajes. No copiar una VM en ejecución entre equipos. Si se quiere transportar una VM, tratarlo como tarea separada: apagado completo, copia verificada, autorización/licencias, seguridad, espacio y restauración en destino compatible. Mantener las dos instalaciones independientes, validar UUID/rutas localmente. Las claves SSH por equipo y huellas nunca deben copiarse a repositorio.

## Qué hacer si se pierde el chat o un ordenador
Clonar el repo en equipo nuevo, seleccionar rama, leer AGENTS.md y docs/continuidad. Comprobar update.json, changelog y CI; restaurar solo datos locales de su propia copia independiente y verificar el equipo antes de usar VM. Para reanudar el trabajo, indicar el repositorio, la rama, el commit y la tarea. Usar [AGENTS.md](../../AGENTS.md) y el [estado del proyecto](ESTADO-Y-HOJA-DE-RUTA.md) como referencia. Comprobar en cada equipo qué motor está activo y qué opciones se recuerdan para su perfil.

## Referencias oficiales de Codex y ChatGPT
- https://developers.openai.com/codex/guides/agents-md
- https://developers.openai.com/codex/cli
- https://developers.openai.com/codex/cloud
- https://help.openai.com/en/articles/10169521-projects-in-chatgpt

Las opciones disponibles dependen de la cuenta y del entorno. Instalar la CLI no garantiza el acceso a Cloud ni a los conectores.
