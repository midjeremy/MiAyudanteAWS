# Runbooks de operación

Procedimientos paso a paso para operar Mi Ayudante en AWS. Cada runbook dice **cuándo usarlo**, **qué hacer** y
**cómo comprobar** que quedó bien.

Convenciones:

- `EC2$` es una terminal en el servidor: `ssh -i labsuser.pem ubuntu@mi-ayudante.cl`.
- `CloudShell$` es la consola de AWS, que ya trae `aws` configurado.
- El código está en `/home/ubuntu/MiAyudanteAWS`, el entorno virtual en `venv/` y el `.env` en la raíz.
- Los comandos de Django se corren así:
  `cd /home/ubuntu/MiAyudanteAWS/backend_api && ../venv/bin/python manage.py …`

| # | Runbook | Cuándo |
|---|---|---|
| 1 | [Encender y apagar el Learner Lab](#1-encender-y-apagar-el-learner-lab) | Al inicio y al final de cada sesión |
| 2 | [Desplegar un cambio](#2-desplegar-un-cambio) | Al fusionar un PR en `main` |
| 3 | [Volver a una versión anterior](#3-volver-a-una-versión-anterior) | Un deploy pasó la prueba de humo, pero algo quedó mal |
| 4 | [El sitio no responde o da error 5xx](#4-el-sitio-no-responde-o-da-error-5xx) | Alarma `miayudante-health-deep`, página «error del servidor» |
| 5 | [Llegó una alarma de CloudWatch](#5-llegó-una-alarma-de-cloudwatch) | Correo de SNS con estado ALARM |
| 6 | [Falló un lote del scraper](#6-falló-un-lote-del-scraper) | Correo «ERROR» o «PARCIAL» del ETL |
| 7 | [Restaurar la base de datos](#7-restaurar-la-base-de-datos) | Datos borrados o dañados; simulacro CP-13 |
| 8 | [Certificado HTTPS](#8-certificado-https) | El navegador avisa de un certificado vencido o inválido |
| 9 | [El asistente no responde](#9-el-asistente-no-responde) | El chat dice «no está disponible» |
| 10 | [Reportes de KPI y SLA](#10-reportes-de-kpi-y-sla) | Cierre de mes o informe |
| 11 | [Solicitudes de la Ley 21.719](#11-solicitudes-de-la-ley-21719) | Una persona pide sus datos o borrar su cuenta |
| 12 | [Rotar secretos](#12-rotar-secretos) | Una clave se expuso o se cambia un integrante del equipo |
| 13 | [Trasladar a otra cuenta de AWS](#13-trasladar-a-otra-cuenta-de-aws) | Cambio de cuenta del Learner Lab |

---

## 1. Encender y apagar el Learner Lab

**Al encender** (*Start Lab*):

1. Espera a que el círculo de AWS quede en verde. La EC2 y la RDS arrancan solas, en 2 a 5 minutos.
2. Comprueba el sitio:
   ```bash
   curl -s https://mi-ayudante.cl/health/deep
   ```
   Debe responder `200` con `"estado": "ok"`.
3. En GitHub, en *Settings › Secrets and variables › Actions › Variables*, pon `MONITOR_EXTERNO` = `true`. Así el
   monitor externo revisa el sitio cada 15 minutos desde fuera de AWS.
4. Al arrancar, la alarma `miayudante-monitor-sin-datos` puede llegar en ALARM y pasar a OK en pocos minutos. Es
   normal.

**Al apagar:**

1. Pon `MONITOR_EXTERNO` = `false`, para que el monitor externo no falle con el lab apagado.
2. Si hay un deploy o un simulacro en curso, espera a que termine.
3. *End Lab*.

Al encender, el cron revisa cada hora si el catálogo tiene más de 7 días. Si es así, corre los scrapers solo, en
el minuto 17 (INACAP) y en el 47 (Duoc UC).

---

## 2. Desplegar un cambio

1. **PR hacia `main`.** El CI (Backend Django, Frontend PHP, pip-audit, Terraform y SonarCloud) tiene que quedar
   en verde, y alguien del equipo tiene que aprobar la revisión.
2. **Fusionar.** Se crea la run «Deploy Backend & BFF a EC2». Su CI corre otra vez y después el job `deploy` queda
   esperando.
3. **Aprobar.** En *Actions*, abre la run y usa *Review deployments* › `produccion` › *Approve and deploy*.
   - Solo corre un deploy a la vez. Si hay varias runs en cola, se puede rechazar la más antigua y aprobar solo la
     más nueva, que trae todo `main`.
4. **Lo que hace el deploy, en orden:**
   1. `git checkout` de `main`.
   2. Actualiza el `.env`: escribe los secretos de GitHub y fija `DB_SSLMODE=require`.
   3. `pip install`.
   4. Si hay migraciones pendientes, **snapshot de RDS** (`respaldo_previo_despliegue`). Si el snapshot falla, el
      deploy se detiene sin tocar la base.
   5. Si `AMI_PREVIA=true`, **AMI de la EC2** sin reiniciar. Se guardan las 2 últimas.
   6. Instala Nginx, Gunicorn, el cron y logrotate desde `infraestructura_aws/servidor/`.
   7. `migrate` y certificado de Let's Encrypt.
   8. Reinicia Gunicorn, PHP-FPM y Nginx.
   9. **Prueba de humo** (`prueba_humo.sh`): `/health/deep`, inicio, buscador, API de filtros, comparador, página
      404, HSTS, CSP y la redirección HTTP→HTTPS.
      - **Si falla**, vuelve al commit anterior, reinicia los servicios y el job termina en rojo.
5. **Comprobar:** el job `deploy` queda en verde y el log termina con «Prueba de humo: todo OK». Revisa a mano la página
   que cambió.
   - Para cambios de frontend se puede correr el E2E:
     ```bash
     node scripts/e2e/casos_prueba.js https://mi-ayudante.cl r.md
     ```

**Si el deploy falla antes de la prueba de humo:**

- Lee el paso que falló en el log de Actions.
- Los fallos típicos son:
  - apt bloqueado: el deploy reintenta solo;
  - PHP anterior a 8.5.12 o sin `mbstring`;
  - certbot sin certificado previo;
  - `migrate` falló: la base quedó con el snapshot previo; ver [runbook 7](#7-restaurar-la-base-de-datos).
- Corrige con un PR nuevo. No se reejecuta una run vieja, porque desplegaría código antiguo.

---

## 3. Volver a una versión anterior

**Lo recomendado:** revertir el PR en GitHub con el botón *Revert*, fusionar ese PR y aprobar su deploy. Queda
registrado en el historial y pasa por la prueba de humo.

**Urgente**, con el sitio roto y sin tiempo para un PR:

```bash
EC2$ cd /home/ubuntu/MiAyudanteAWS && git log --oneline -5      # elegir el commit bueno
EC2$ git checkout -f <commit_bueno>
EC2$ cd backend_api && ../venv/bin/python manage.py migrate --noinput   # solo si no hay migraciones que deshacer
EC2$ sudo systemctl restart gunicorn php8.5-fpm && sudo nginx -t && sudo systemctl reload nginx
EC2$ bash /home/ubuntu/MiAyudanteAWS/infraestructura_aws/servidor/prueba_humo.sh mi-ayudante.cl
```

- Si el cambio malo **incluyó una migración** que borró o cambió datos, no basta con el código: hay que restaurar
  el snapshot previo al deploy ([runbook 7](#7-restaurar-la-base-de-datos)).
- Después, abre el PR de revert igual, para que `main` coincida con lo que está en producción.
- Si el servidor completo quedó dañado, lanza una EC2 desde la última AMI `miayudante-predeploy-*` y mueve a ella
  la IP elástica.

---

## 4. El sitio no responde o da error 5xx

1. **¿Qué capa falla?**
   ```bash
   curl -sI https://mi-ayudante.cl/templates/index.php   # Nginx + PHP
   curl -s  https://mi-ayudante.cl/health/deep           # Django + RDS + catálogo
   ```
   - No hay conexión: la EC2 está apagada (¿el lab terminó?) o Nginx está caído.
   - 502 o 504 en `/health/deep`: Gunicorn.
   - 500 solo en las páginas PHP: PHP-FPM o un error del código PHP.
   - `/health/deep` responde 503 con detalle: no hay conexión a la base o el catálogo quedó casi vacío.
2. **En la EC2:**
   ```bash
   EC2$ systemctl status gunicorn php8.5-fpm nginx --no-pager
   EC2$ sudo journalctl -u gunicorn -n 100 --no-pager
   EC2$ sudo tail -n 50 /var/log/nginx/error.log /var/log/php8.5-fpm.log
   EC2$ sudo nginx -t
   ```
3. **Reiniciar:**
   ```bash
   EC2$ sudo systemctl restart gunicorn php8.5-fpm && sudo systemctl reload nginx
   ```
4. **Si falla la base:**
   - Revisa en RDS que `miayudante-db` esté `available`.
   - Revisa las alarmas `miayudante-rds-*`.
   - Revisa que el `.env` tenga el `DB_HOST` correcto.
5. **Si falla S3:**
   - El deploy avisa «no se pudo acceder al bucket».
   - Revisa que la EC2 tenga el rol `LabInstanceProfile` y que el `.env` tenga `AWS_USAR_ROL_INSTANCIA=True`.
6. **Disco lleno:**
   - Revísalo con `df -h /`.
   - Los logs de cron rotan cada semana. Limpia `/tmp` y los paquetes de traslado viejos en `/home/ubuntu`.
7. **Comprobar:** `prueba_humo.sh mi-ayudante.cl` termina en OK y la alarma vuelve a OK.

Mientras PHP o Gunicorn estén caídos, Nginx muestra `frontend/errores/servidor.html`, que no depende de PHP.

---

## 5. Llegó una alarma de CloudWatch

Los avisos llegan por SNS (`miayudante-alertas`) a `alertas@mi-ayudante.cl`.

| Alarma | Qué significa | Qué hacer |
|---|---|---|
| `miayudante-health-deep` | `/health/deep` falló varios minutos seguidos | [Runbook 4](#4-el-sitio-no-responde-o-da-error-5xx) |
| `miayudante-monitor-sin-datos` | El monitor dejó de publicar la métrica: la EC2 está apagada o el cron no corre | Si el lab está apagado, es esperable. Si está encendido: `EC2$ tail /home/ubuntu/monitor_salud.log` y `ls /etc/cron.d/` |
| `miayudante-ec2-estado` | Falló el chequeo de estado de la EC2 (hardware o red) | En EC2, *Reboot*. Si sigue, *Stop* y *Start*, que la mueve de host. La IP elástica se mantiene |
| `miayudante-ec2-cpu` | CPU alta sostenida | `EC2$ top`. Normalmente es el scraper de INACAP (Chrome), que pasa solo. Si no, revisa Gunicorn |
| `miayudante-rds-almacenamiento` | Queda poco espacio en la RDS | Revisa qué tabla crece. Aumenta el almacenamiento en RDS (*Modify*) o con Terraform |
| `miayudante-rds-conexiones` | Demasiadas conexiones a la base | Reinicia Gunicorn. Revisa que no haya scrapers duplicados (`ps aux \| grep manage.py`) |

Cuando la alarma vuelve a OK, llega otro correo. Anota el incidente en el registro de cambios del informe si
afectó el servicio.

---

## 6. Falló un lote del scraper

Un lote en ERROR **no publica nada**: el catálogo sigue con los datos del último lote válido. Un lote PARCIAL
carga lo que pudo.

1. **Ver el log:**
   ```bash
   EC2$ tail -n 100 /home/ubuntu/scraper_inacap.log    # o scraper_duoc.log
   ```
2. **Ver el lote y su cobertura (KPI-01):**
   ```bash
   EC2$ ../venv/bin/python manage.py reporte_kpi01 --faltantes
   ```
   También se puede ver en el admin, en *Lotes del ETL*: estado, N_ref, cargadas, cobertura y faltantes.
3. **Causas comunes:**
   - el portal cambió su HTML: hay que ajustar el spider o el scraper con un PR;
   - el portal no respondió: se reintenta en la hora siguiente;
   - Chrome perdió la ventana (INACAP): el comando reintenta solo.
4. **Correrlo a mano**, con el candado para no chocar con el cron:
   ```bash
   EC2$ flock -n /tmp/miayudante_scraper.lock ../venv/bin/python manage.py run_duoc_scraper
   EC2$ flock -n /tmp/miayudante_scraper.lock ../venv/bin/python manage.py run_inacap_scraper
   ```
   - Para probar con pocas carreras: `--limite 5`.
   - Para una sola carrera de INACAP: `--carrera "<nombre>"`. Ese modo no registra cobertura.
5. **Comprobar:** el lote queda en OK, con cobertura ≥ 95 %, y el buscador muestra los datos nuevos.

---

## 7. Restaurar la base de datos

**Simulacro (CP-13).** Mide el RTO y el RPO sin tocar producción. Se corre en CloudShell:

```bash
CloudShell$ curl -sO https://raw.githubusercontent.com/midjeremy/MiAyudanteAWS/main/infraestructura_aws/servidor/simulacro_cp13.sh
CloudShell$ bash simulacro_cp13.sh 2>&1 | tee cp13.log
```

- Restaura `miayudante-db` al último punto en el tiempo en `miayudante-cp13`.
- Levanta una EC2 desde la última AMI, sin cron y apuntando a la copia.
- Comprueba el sitio y la API, imprime el RTO y el RPO, y borra todo al final.
- Si se corta a mitad de camino, limpia con `bash simulacro_cp13.sh --limpiar` y espera
  `aws rds wait db-instance-deleted --db-instance-identifier miayudante-cp13` antes de reintentar.

**Restauración real.** Los datos de producción se perdieron o se dañaron.

1. **Elegir el punto de restauración:**
   - el snapshot `miayudante-predeploy-*` previo al deploy que rompió la base;
   - o un punto en el tiempo, porque RDS guarda 7 días.
2. **Restaurar en una base nueva**, sin tocar la actual:
   ```bash
   CloudShell$ aws rds restore-db-instance-to-point-in-time --source-db-instance-identifier miayudante-db \
     --target-db-instance-identifier miayudante-db-restaurada --restore-time 2026-12-17T03:00:00Z \
     --db-subnet-group-name <el de miayudante-db> --vpc-security-group-ids <el de miayudante-db> --no-publicly-accessible
   # o desde un snapshot: aws rds restore-db-instance-from-db-snapshot --db-snapshot-identifier <id> ...
   CloudShell$ aws rds wait db-instance-available --db-instance-identifier miayudante-db-restaurada
   ```
3. **Apuntar la app a la copia:**
   - en el `.env` de la EC2, cambia `DB_HOST` al endpoint de `miayudante-db-restaurada`;
   - reinicia los servicios con `sudo systemctl restart gunicorn`;
   - corre `prueba_humo.sh mi-ayudante.cl`.
   - **Ley 21.719:** la copia trae de vuelta las cuentas eliminadas después de su fecha. Si la base vieja todavía
     se puede leer, elimina en la restaurada las cuentas que ya no estaban en la vieja; elimina también las que se
     pidieron por `privacidad@mi-ayudante.cl` después de la fecha de la copia. Después corre
     `purgar_cuentas_inactivas`.
4. **Comprobar:** inicia sesión con una cuenta de prueba y revisa el catálogo, los favoritos y el último resultado
   del test.
5. **Después:**
   - deja la base vieja detenida unos días como evidencia y luego bórrala;
   - actualiza Terraform (`terraform import` o renombrar) para que el estado coincida;
   - registra el RTO y el RPO reales.

`miayudante-db` tiene protección contra borrado. Para eliminarla hay que desactivarla antes, a propósito.

---

## 8. Certificado HTTPS

- Certbot renueva solo (`certbot.timer`) y recarga Nginx.
- Cada deploy vuelve a pedir el certificado. Si la renovación falla, sigue usando el vigente.

```bash
EC2$ sudo certbot certificates                # vencimiento
EC2$ sudo certbot renew --dry-run             # probar la renovación
EC2$ sudo certbot renew && sudo systemctl reload nginx
```

Si falla, revisa:

- que el registro DNS `A` de `mi-ayudante.cl` en Cloudflare apunte a la IP elástica;
- que el proxy de Cloudflare no bloquee `/.well-known/acme-challenge/`;
- que el puerto 80 esté abierto en el security group.

---

## 9. El asistente no responde

1. **Confirmar la falla.** El widget muestra «El asistente no está disponible». El resto del sitio sigue
   funcionando: es el comportamiento esperado del CP-10.
2. **Ver el log:**
   ```bash
   EC2$ sudo journalctl -u gunicorn -n 200 --no-pager | grep -i -E "openai|asistente"
   ```
3. **Causas comunes:**
   - `OPENAI_API_KEY` vencida o sin saldo: cámbiala en el `.env` y reinicia Gunicorn
     ([runbook 12](#12-rotar-secretos));
   - límite de 10 mensajes por minuto por IP: responde 429 y es normal;
   - OpenAI caído: revisa status.openai.com.
4. **Comprobar:** una consulta como «¿Cuánto dura Analista Programador?» responde en menos de 5 s.
   - Para medir la latencia del KPI-02, usa la misma batería de 10 consultas del informe.

---

## 10. Reportes de KPI y SLA

```bash
EC2$ ../venv/bin/python manage.py reporte_kpi01 --faltantes                 # KPI-01: cobertura por lote
EC2$ ../venv/bin/python manage.py reporte_kpi04 --desde 2026-12-01 --hasta 2026-12-31   # KPI-04: tests terminados
EC2$ ../venv/bin/python manage.py reporte_disponibilidad --instancia <id-ec2> --desde 2026-12-01 --hasta 2026-12-31   # KPI-05
EC2$ ../venv/bin/python manage.py exportar_resultados_anonimos --salida /tmp/resultados.csv   # CSV sin datos personales
```

- `reporte_disponibilidad` solo cuenta los minutos con la EC2 encendida.
- CloudWatch guarda las métricas de 1 minuto durante 15 días, así que conviene correrlo cada semana.

---

## 11. Solicitudes de la Ley 21.719

- **Acceso y portabilidad:** la persona descarga sus datos en *Perfil › Mis datos*.
- **Rectificación:** se hace en *Perfil*.
- **Supresión:** se hace en *Perfil › Eliminar mi cuenta*. Si la pide por correo a `privacidad@mi-ayudante.cl`:
  1. verifica la identidad respondiendo desde la misma dirección registrada;
  2. elimina la cuenta en el admin (*Usuarios*). Se borran en cascada los resultados, los favoritos y el
     consentimiento.
- **Plazo de conservación:** la purga corre sola el día 1 de cada mes y elimina las cuentas sin acceso en 24
  meses. Para revisarla a mano:
  ```bash
  EC2$ ../venv/bin/python manage.py purgar_cuentas_inactivas --simular    # solo informa cuántas se borrarían
  ```
- **Reclamo ante la Agencia:** si una persona reclama ante la Agencia de Protección de Datos Personales, la persona
  responsable de privacidad reúne la solicitud original, la respuesta y las fechas, y contesta a la Agencia.
- **Brecha de seguridad** (acceso no autorizado, filtración, pérdida o alteración de datos personales). La
  coordina la persona responsable de privacidad, que es el Líder Cloud
  ([`cumplimiento/RESPONSABLE_PRIVACIDAD.md`](../cumplimiento/RESPONSABLE_PRIVACIDAD.md)), con el/la jefe/a de proyecto:
  1. **Guarda la evidencia antes de tocar nada:** copia los logs de Nginx y Gunicorn de la EC2
     (`/var/log/nginx/`, `journalctl -u gunicorn`) y saca un snapshot manual de RDS.
  2. **Contén el incidente:** rota los secretos ([runbook 12](#12-rotar-secretos)), cierra el acceso que se usó y,
     si hace falta, revoca las sesiones.
  3. **Evalúa:** qué datos (revisa [`cumplimiento/REGISTRO_TRATAMIENTO.md`](../cumplimiento/REGISTRO_TRATAMIENTO.md)),
     de cuántas personas, desde cuándo, y si hay riesgo para ellas.
  4. **Avisa a la Agencia** por su canal oficial, sin dilaciones indebidas, si hay un riesgo razonable para los
     derechos de las personas. Incluye qué pasó, qué datos, cuántas personas y qué se hizo.
  5. **Avisa a las personas afectadas** por correo, en lenguaje claro, cuando la brecha puede afectarlas: qué
     pasó, qué datos, qué hicimos y qué pueden hacer (por ejemplo, cambiar su contraseña). Es obligatorio si hay
     datos de menores de 14 años, datos sensibles o datos económicos; Mi Ayudante no guarda ninguno de esos, pero
     igual se avisa si hay riesgo.
  6. **Registra** el incidente (fecha, alcance, medidas, avisos enviados) aunque no se haya notificado, y anota qué
     se cambia para que no se repita.

---

## 12. Rotar secretos

| Secreto | Dónde vive | Cómo rotarlo |
|---|---|---|
| Contraseña de RDS | `.env` de la EC2 (`DB_PASSWORD`) | RDS › *Modify* › nueva contraseña, con *Apply immediately*. Actualiza el `.env` y reinicia Gunicorn. En Terraform, pásala con `-var "db_password=..."`; nunca va en el repositorio |
| `OPENAI_API_KEY` | `.env` | Crea una clave nueva en OpenAI, cámbiala en el `.env`, reinicia Gunicorn y revoca la anterior |
| `SMTP_USUARIO` / `SMTP_CLAVE` | Secretos de GitHub, que el deploy copia al `.env` | Cambia el secreto en GitHub y despliega. Comprueba con `manage.py probar_correo` |
| `EC2_SSH_KEY` / `EC2_HOST` | Secretos de GitHub | Cambian en cada cuenta del Learner Lab. Usa la llave PEM y la IP elástica de *AWS Details* |
| `SECRET_KEY` | `.env` | **Cuidado:** al cambiarla se invalidan las sesiones y los JWT, y dejan de funcionar los códigos de recuperación del doble factor. Rotarla solo si se expuso, y avisar a las personas con doble factor |

Después de rotar: prueba de humo, inicio de sesión de prueba y una consulta al asistente.

---

## 13. Trasladar a otra cuenta de AWS

Sigue [`TRASLADO.md`](TRASLADO.md).

- La base viaja con `manage.py traslado exportar` / `importar` / `verificar`, porque los snapshots cifrados con
  `aws/rds` no se pueden compartir entre cuentas.
- El `.env` tiene que ser el mismo, para que la `SECRET_KEY` no cambie.
