# Mi Ayudante

Plataforma de orientación vocacional para estudiantes que eligen una carrera técnico-profesional en Chile.
Reúne en un solo catálogo la oferta de **INACAP** y **Duoc UC** (aranceles, matrícula, sedes, jornadas, mallas y
menciones), permite comparar dos carreras, responder un **test vocacional Ikigai** de 40 preguntas y consultar a un
**asistente con IA** que responde solo con datos del catálogo.

Sitio en producción: **https://mi-ayudante.cl** · Documentación de la API: `/api/v1/docs/`

## Arquitectura

```text
Navegador ──HTTPS──> Nginx (EC2) ──┬── PHP 8.5-FPM (frontend/BFF) ──HTTP──┐
                                   └── Gunicorn + Django 6.1 (API REST) <─┘
                                              │            │          │
                                   PostgreSQL RDS     Bucket S3     OpenAI
                                   (catálogo, cuentas, (mallas PDF) (asistente,
                                    resultados del test)             gpt-4o-mini)

Scrapers (cron en la EC2): INACAP con Selenium y Duoc UC con Scrapy → ETL por lotes → RDS y S3
Monitoreo: /health/deep cada minuto → CloudWatch → alarmas por SNS a alertas@mi-ayudante.cl
```

- **AWS (Learner Lab):** una EC2 con IP elástica, RDS PostgreSQL cifrada (7 días de respaldo automático), S3
  privado y CloudWatch y SNS. Todo se describe en Terraform (`infraestructura_aws/`), con el estado en S3.
- **El Learner Lab apaga la EC2 al terminar cada sesión**, así que el sitio solo está disponible con el lab
  encendido. Ver [Encender y apagar el Learner Lab](infraestructura_aws/RUNBOOKS.md#1-encender-y-apagar-el-learner-lab).

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| `backend_api/` | Proyecto Django. Apps: `scraper` (catálogo, ETL, API y comandos de operación), `Test_Ikigai` (test vocacional), `chatbot` (asistente), `usuarios` (cuentas, JWT, doble factor y derechos de la Ley 21.719) y `Recuperacion_email` (recuperar contraseña) |
| `frontend/` | BFF en PHP: `templates/` (páginas), `static/` (CSS, JS e imágenes) y `errores/` (páginas de error estáticas de Nginx) |
| `infraestructura_aws/` | Terraform y `servidor/`, con los archivos que el deploy instala en la EC2 (Nginx, Gunicorn, cron, logrotate, monitor, prueba de humo y simulacro CP-13) |
| `scripts/` | Pruebas E2E con Playwright (`e2e/`) y el generador del lock de dependencias del CI |
| `.github/workflows/` | CI, deploy a la EC2, validación de Terraform y monitor externo |

Documentación de operación:

- [`infraestructura_aws/RUNBOOKS.md`](infraestructura_aws/RUNBOOKS.md): procedimientos del día a día y ante incidentes.
- [`infraestructura_aws/SEGURIDAD.md`](infraestructura_aws/SEGURIDAD.md): controles de seguridad y acciones pendientes del equipo.
- [`infraestructura_aws/TRASLADO.md`](infraestructura_aws/TRASLADO.md): mover el sistema completo a otra cuenta de AWS.
- [`scripts/e2e/README.md`](scripts/e2e/README.md): casos de prueba CP-01 a CP-14 y cómo se ejecuta cada uno.

## Desarrollo local

Requisitos: Python 3.14, PostgreSQL 16 y PHP 8.5 con `mbstring`. Opcional: Google Chrome, para el scraper de
INACAP.

1. **Base de datos y entorno virtual**

   ```bash
   createdb miayudante
   python3 -m venv venv && . venv/bin/activate
   pip install -r requirements.txt
   ```

2. **`.env` en la raíz del repositorio.** No se sube al repositorio. `settings.py` lo lee desde ahí.

   ```dotenv
   SECRET_KEY=una-clave-larga-solo-para-desarrollo
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   DB_NAME=miayudante
   DB_USER=postgres
   DB_PASSWORD=...
   DB_HOST=127.0.0.1
   OPENAI_API_KEY=...        # solo para probar el asistente
   ```

   En producción, además, `DOMINIO`, `DB_SSLMODE=require`, `AWS_STORAGE_BUCKET_NAME`, `AWS_USAR_ROL_INSTANCIA=True`, las variables
   `SMTP_*` y `CORREO_ALERTAS`. El deploy escribe las que vienen de GitHub.

3. **Backend**

   ```bash
   cd backend_api
   python manage.py migrate
   python manage.py createcachetable
   python manage.py cargar_preguntas_ikigai
   python manage.py runserver 8000
   ```

4. **Frontend.** En otra terminal, desde la raíz:

   ```bash
   php -S 127.0.0.1:8080 -t frontend
   ```

   Abre http://127.0.0.1:8080/templates/index.php. Para probar el frontend contra la API de producción, sin datos
   locales, lánzalo con `MIAYUDANTE_API_URL=https://mi-ayudante.cl php -S 127.0.0.1:8080 -t frontend`.

5. **Catálogo.** Opcional, demora entre 20 y 40 minutos por institución:

   ```bash
   python manage.py run_duoc_scraper --limite 20 --sin-pdf
   python manage.py run_inacap_scraper --limite 5
   ```

## Pruebas

```bash
cd backend_api && python manage.py test               # 341 pruebas del backend (requiere PostgreSQL)
node scripts/e2e/casos_prueba.js https://mi-ayudante.cl resultados.md   # E2E CP-01 a CP-10 (Playwright)
```

El CI (`.github/workflows/ci.yml`) corre en cada PR:

- **Backend Django:** pruebas, migraciones pendientes, esquema OpenAPI sin advertencias y `collectstatic`.
- **Dependencias:** `pip-audit` sobre `requirements-ci.lock`, con hashes.
- **Frontend PHP:** `php -l` de cada archivo.
- **Terraform:** `fmt` y `validate`.
- **SonarCloud:** análisis de calidad y seguridad.

## Flujo de cambios

1. Rama desde `main` con prefijo `feat-`, `fix-` o `chore-`.
2. PR hacia `main`. Necesita el CI en verde y una revisión aprobada.
3. Al fusionar, el workflow **Deploy** corre el CI otra vez y espera la aprobación del environment `produccion`.
   Después hace lo siguiente:
   - respalda: AMI de la EC2 y, si hay migraciones, snapshot de RDS;
   - instala y migra;
   - corre la prueba de humo. **Si falla, vuelve solo al commit anterior.**

Detalle en [Desplegar un cambio](infraestructura_aws/RUNBOOKS.md#2-desplegar-un-cambio).

## Seguridad y datos personales

- Repositorio **público**: no se suben `.env`, llaves, `terraform.tfvars`, `tfstate` ni paquetes de traslado.
- Contraseñas con el hash de Django, JWT con revocación al cerrar sesión, doble factor (TOTP), límite de intentos
  y cabeceras de seguridad en Nginx.
- **Ley 21.719:**
  - consentimiento versionado;
  - descarga y corrección de los datos propios;
  - eliminación de la cuenta;
  - purga de las cuentas inactivas por 24 meses;
  - los mensajes al asistente no se guardan.
- **Cumplimiento** (carpeta [`cumplimiento/`](cumplimiento/)):
  - [registro de actividades de tratamiento](cumplimiento/REGISTRO_TRATAMIENTO.md);
  - [encargados y transferencia internacional](cumplimiento/ENCARGADOS.md) (AWS, OpenAI, Brevo, Cloudflare y Google);
  - [responsable de privacidad](cumplimiento/RESPONSABLE_PRIVACIDAD.md);
  - [matriz de controles del Anexo A de ISO 27001:2022](cumplimiento/MATRIZ_ISO27001.md).
