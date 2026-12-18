# Registro de actividades de tratamiento

Inventario de los datos personales que trata Mi Ayudante (Ley N.° 21.719): qué datos, para qué, con qué base,
cuánto tiempo y quién accede. Se revisa cada vez que una funcionalidad nueva guarda o envía datos personales, y
al menos una vez por semestre.

- **Responsable:** Equipo Mi Ayudante (proyecto de título, Ingeniería en Informática, INACAP).
- **Contacto:** `privacidad@mi-ayudante.cl`, que atiende la persona designada como responsable de privacidad
  ([RESPONSABLE_PRIVACIDAD.md](RESPONSABLE_PRIVACIDAD.md)).
- **Última revisión:** 17/12/2026, con la política de privacidad versión `2026-12`.

## Resumen

| # | Actividad | Datos | Finalidad | Base legal | Conservación | Encargados |
|---|---|---|---|---|---|---|
| T1 | Cuentas de usuario | Correo, nombre, apellidos, hash de la contraseña, fecha de alta y último acceso | Crear y mantener la cuenta | Consentimiento | Hasta que la persona la elimine o tras 24 meses sin acceso | AWS |
| T2 | Constancia de consentimiento | Versión de la política aceptada, declaración de edad mínima, fecha | Demostrar el consentimiento | Obligación legal (deber de acreditar el consentimiento) | Mientras exista la cuenta | AWS |
| T3 | Resultados del test Ikigai | Respuestas y puntajes por dimensión y área | Guardar y mostrar el resultado del test | Consentimiento | Hasta que la persona los borre, elimine la cuenta o se purgue | AWS |
| T4 | Carreras guardadas | Ofertas guardadas y fecha | Mostrarlas al volver | Consentimiento | Hasta que la persona las quite o elimine la cuenta | AWS |
| T5 | Doble factor | Secreto TOTP, hashes de los códigos de recuperación | Proteger la cuenta | Consentimiento (la persona lo activa) | Hasta desactivarlo o eliminar la cuenta | AWS |
| T6 | Recuperación de contraseña | Correo, nombre, hash del código, intentos | Restablecer el acceso | Consentimiento | El código vence a los 10 minutos; el registro se borra con la cuenta | AWS, Brevo |
| T7 | Sesiones (JWT) | Identificador del token, usuario, vencimiento | Mantener y cerrar sesiones | Consentimiento (ejecución del servicio pedido) | Hasta que vence el token (limpieza cada hora) | AWS |
| T8 | Mensajes al asistente | Texto que escribe la persona y el historial de la conversación | Responder la consulta | Consentimiento (uso voluntario) | No se guardan en Mi Ayudante; OpenAI hasta 30 días | OpenAI, AWS (tránsito) |
| T9 | Seguridad del servicio | Dirección IP | Prevenir abusos y fuerza bruta | Interés legítimo | Registro de accesos de Nginx: 14 días. Contadores de intentos: 1 a 15 minutos | AWS |
| T10 | Copias de respaldo | Todo lo anterior que esté en la base | Recuperar el servicio tras una falla | Interés legítimo | Respaldo diario: 7 días. Snapshot previo al despliegue: los 3 últimos | AWS |
| T11 | Indicadores (KPI-04) | Intento anónimo: identificador aleatorio, fechas, si había sesión | Medir el uso del test | No es dato personal (no se vincula a una persona) | Indefinido | AWS |
| T12 | Solicitudes de derechos por correo | Correo, nombre y lo que la persona escriba a `privacidad@` | Responder el derecho ejercido | Obligación legal (responder en plazo) | Hasta responder y anotar la solicitud en el registro de `RESPONSABLE_PRIVACIDAD.md`; luego se borra del buzón | Cloudflare, Google |

Ninguna actividad trata **datos sensibles** ni toma **decisiones automatizadas** sobre la
persona: el test es autoexploración y el asistente solo recomienda carreras del catálogo.

## Detalle

### T1. Cuentas de usuario

- **Dónde:** tabla `auth_user` en RDS (PostgreSQL, `us-east-1`).
- **Código:** `backend_api/usuarios/`, registro en `frontend/templates/registro.php`.
- **Titulares:** personas de 14 años o más (`EDAD_MINIMA_CUENTA` en `usuarios/privacidad.py`).
- **Acceso:** la propia persona (*Perfil*); el staff del admin de Django, con doble factor.
- **Derechos:** descarga (*Perfil › Mis datos*), corrección del nombre y eliminación de la cuenta, con borrado en
  cascada de T2 a T7.
- **Conservación:** `purgar_cuentas_inactivas` corre el día 1 de cada mes y elimina las cuentas sin acceso en 24
  meses (`MESES_INACTIVIDAD_PARA_BORRAR`).

### T2. Constancia de consentimiento

- **Dónde:** modelo `usuarios.Consentimiento`.
- Por minimización **no** guarda la IP ni el navegador.
- Si cambia la política se sube `VERSION_POLITICA` y la persona la acepta de nuevo al iniciar sesión.

### T3. Resultados del test Ikigai

- **Dónde:** modelo `Test_Ikigai.Resultado`. Solo se guarda si la persona hizo el test con sesión iniciada.
- **Uso secundario:** `exportar_resultados_anonimos` produce datos agregados por mes para el informe, sin
  identificar a nadie.

### T4. Carreras guardadas

- **Dónde:** modelo `usuarios.Favorito`.

### T5. Doble factor

- **Dónde:** modelo `usuarios.SegundoFactor`. Los códigos de recuperación se guardan como hash.

### T6. Recuperación de contraseña

- **Dónde:** modelo `Recuperacion_email.CodigoRecuperacion` (solo el hash del código).
- El correo con el código sale por el SMTP de Brevo (`SMTP_HOST` = `smtp-relay.brevo.com`), encargado con DPA.
- **Mejora pendiente:** los registros de códigos usados o vencidos se quedan hasta que se borra la cuenta. Conviene
  borrarlos a las 24 horas con una tarea programada, igual que `flushexpiredtokens`.

### T7. Sesiones

- **Dónde:** tablas `token_blacklist_*` de simplejwt y la caché `miayudante_cache`.
- `flushexpiredtokens` corre cada hora y borra los tokens vencidos.

### T8. Mensajes al asistente

- **Código:** `backend_api/chatbot/`. El endpoint es público (`AllowAny`) y **no** envía a OpenAI el nombre, el
  correo ni el identificador de la cuenta.
- La política y el chat piden no escribir datos personales.
- OpenAI (API) no usa los datos para entrenar y los conserva hasta 30 días para detectar abusos
  ([ENCARGADOS.md](ENCARGADOS.md)).

### T9. Seguridad del servicio (IP)

| Dónde queda la IP | Para qué | Cuánto tiempo |
|---|---|---|
| `/var/log/nginx/access.log` en la EC2 | Diagnóstico de errores y abusos | 14 días (rotación diaria por defecto de Nginx en Ubuntu) |
| Caché `miayudante_cache`: contadores de DRF (login, registro, 2FA, chatbot, recuperación) | Límite de intentos | Lo que dura la ventana del límite (1 minuto) |
| Caché `miayudante_cache`: bloqueo del login del admin | Bloqueo de 15 minutos tras 5 claves erróneas | 15 minutos |
| Zona `limit_req` de Nginx (memoria) | 5 intentos por minuto en `/admin/login/` | Solo en memoria, se pierde al reiniciar |

- La IP no se vincula a la cuenta ni a la constancia de consentimiento.
- Los logs de cron (`miayudante-logrotate`, 8 semanas) solo registran conteos y estados, sin datos personales.
- **Por verificar en la EC2:** que `/etc/logrotate.d/nginx` siga con `daily` y `rotate 14`.

### T10. Copias de respaldo

- **RDS:** respaldo automático diario con `backup_retention_period = 7` (`infraestructura_aws/main.tf`).
- **Snapshot previo al despliegue:** `respaldo_previo_despliegue` conserva los 3 últimos.
- **AMI de la EC2:** se guardan las 2 últimas. El disco de la EC2 no tiene la base de datos, pero sí los logs de
  Nginx (T9).
- Una cuenta eliminada sigue en las copias hasta que rotan. Si se restaura una copia
  ([RUNBOOKS.md, runbook 7](../infraestructura_aws/RUNBOOKS.md#7-restaurar-la-base-de-datos)), se vuelven a
  eliminar las cuentas borradas después de la fecha de la copia.

## Transferencias internacionales

Todos los encargados están en Estados Unidos. Detalle y garantías en [ENCARGADOS.md](ENCARGADOS.md).
