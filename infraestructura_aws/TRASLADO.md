# Traslado de Mi Ayudante a otra cuenta de AWS (Learner Lab)

Guía para mover el sistema completo a una cuenta nueva **sin perder datos**: cuentas de usuario (con su doble
factor), resultados del test, favoritos, catálogo, menciones y las mallas en PDF del bucket S3.

**Por qué no basta con un snapshot de RDS:** está cifrado con la clave administrada `aws/rds`, y AWS no permite
compartir esos snapshots con otra cuenta. Por eso la base viaja como respaldo lógico (`pg_dump`) con el comando
`manage.py traslado`, que además descarga el bucket y, al importar, compara fila por fila con el origen.

**Por qué hay que llevar el mismo `.env`:** los códigos de recuperación del doble factor se firman con la
`SECRET_KEY`. Con otra clave, esos códigos dejan de funcionar.

Duración aproximada: 1 h 30 min (la RDS nueva tarda unos 10 minutos en crearse). Conviene hacerlo con las dos
cuentas encendidas y avisar al equipo: desde el paso 2.1 hasta el 4.3 no se hacen cambios en el sitio.

## Requisitos

- Las dos cuentas del Learner Lab encendidas (*Start Lab*).
- En el PC: Terraform, Git y `ssh`/`scp` (PowerShell de Windows 10/11 ya los trae).
- Acceso de administrador al repositorio en GitHub y al DNS de `mi-ayudante.cl` en Cloudflare.
- Este PR fusionado y desplegado en la cuenta **antigua** (así existe `manage.py traslado` en esa EC2).

## Fase 1. Infraestructura en la cuenta nueva

**1.1** En la cuenta nueva, abre *AWS Details* y copia las credenciales de *AWS CLI* en `~/.aws/credentials`
(sección `[default]`). Descarga también la llave **PEM** y guárdala como `labsuser-nueva.pem`.

**1.2** Crea el bucket (Terraform solo lo consulta, porque el Learner Lab bloquea un permiso que necesita para
crearlo). En CloudShell de la cuenta nueva:

```bash
aws s3 mb s3://miayudante-static-$(aws sts get-caller-identity --query Account --output text)
```

**1.3** Aplica Terraform **con un estado nuevo**. El `terraform.tfstate` de la carpeta pertenece a la cuenta
antigua: no lo borres, apártalo.

```bash
cd infraestructura_aws
mv terraform.tfstate terraform.tfstate.cuenta-antigua 2>/dev/null; mv terraform.tfstate.backup terraform.tfstate.backup.cuenta-antigua 2>/dev/null
terraform init
terraform apply -var="db_password=LA_MISMA_DEL_ENV_ANTIGUO" -var="correo_alertas=alertas@mi-ayudante.cl"
```

Usa la misma contraseña de base que hoy está en el `.env` (`DB_PASSWORD`): así el `.env` solo cambia en el host.
Anota las salidas: `servidor_ip_publica`, `base_de_datos_endpoint` y `bucket_mallas`.

**1.4** AWS manda un correo a `alertas@mi-ayudante.cl` para confirmar la suscripción a las alarmas. Ábrelo y
presiona *Confirm subscription*; si no, las alarmas suenan sin avisar a nadie.

**1.5** Espera a que la EC2 termine de instalar PHP, Nginx y Chrome (unos 5 minutos):

```bash
ssh -i labsuser-nueva.pem ubuntu@IP_NUEVA "cloud-init status --wait"
```

## Fase 2. Respaldo en la cuenta antigua

**2.1** Avisa al equipo que empieza el traslado. Para que no corra un scraper a mitad del respaldo, pausa sus
tareas programadas en la EC2 **antigua**:

```bash
ssh -i labsuser-antigua.pem ubuntu@IP_ANTIGUA "sudo mv /etc/cron.d/miayudante-scraper /home/ubuntu/cron-scraper-pausado"
```

**2.2** Exporta la base y el bucket. El comando muestra la ruta del paquete (`/home/ubuntu/traslado-AAAAMMDD-HHMM.tar.gz`):

```bash
ssh -i labsuser-antigua.pem ubuntu@IP_ANTIGUA "cd MiAyudanteAWS/backend_api && ../venv/bin/python manage.py traslado exportar"
```

**2.3** Copia el paquete y el `.env` al PC:

```bash
scp -i labsuser-antigua.pem "ubuntu@IP_ANTIGUA:traslado-*.tar.gz" .
scp -i labsuser-antigua.pem ubuntu@IP_ANTIGUA:MiAyudanteAWS/.env env-antiguo
```

El paquete y el `.env` tienen datos personales y claves: no los subas a GitHub, Drive ni WhatsApp.

## Fase 3. La app en la cuenta nueva

**3.1** Prepara el `.env` nuevo a partir del antiguo. Cambia solo estas líneas (el resto, incluida la
`SECRET_KEY`, queda igual):

| Clave | Valor nuevo |
|---|---|
| `DB_HOST` | `base_de_datos_endpoint` sin el `:5432` final |
| `AWS_STORAGE_BUCKET_NAME` | `bucket_mallas` |
| `ALLOWED_HOSTS` | cambia la IP antigua por `IP_NUEVA` (deja el dominio) |

**3.2** Clona el repositorio en la EC2 nueva y deja el `.env` dentro. El despliegue solo clona si la carpeta no
existe, y necesita el `.env` para conectarse a la base:

```bash
ssh -i labsuser-nueva.pem ubuntu@IP_NUEVA "git clone https://github.com/midjeremy/MiAyudanteAWS.git"
scp -i labsuser-nueva.pem env-nuevo ubuntu@IP_NUEVA:MiAyudanteAWS/.env
ssh -i labsuser-nueva.pem ubuntu@IP_NUEVA "chmod 600 MiAyudanteAWS/.env"
```

**3.3** En GitHub, *Settings → Secrets and variables → Actions → Secrets*, actualiza:

- `EC2_HOST`: `IP_NUEVA`
- `EC2_SSH_KEY`: el contenido completo de `labsuser-nueva.pem` (desde `-----BEGIN` hasta `-----END ...-----`)

**3.4** Despliega a la EC2 nueva: *Actions → Deploy Backend & BFF a EC2 → Run workflow* (rama `main`) y aprueba
el environment `produccion`. Instala el venv, Gunicorn, Nginx y las tareas programadas, y crea las tablas vacías.
Es normal que avise que no pudo obtener el certificado HTTPS: el dominio todavía apunta a la cuenta antigua.

**3.5** Copia el paquete a la EC2 nueva e impórtalo (escribe `si` cuando lo pida):

```bash
scp -i labsuser-nueva.pem traslado-*.tar.gz ubuntu@IP_NUEVA:
ssh -t -i labsuser-nueva.pem ubuntu@IP_NUEVA "cd MiAyudanteAWS/backend_api && ../venv/bin/python manage.py traslado importar ../../traslado-*.tar.gz && sudo systemctl restart gunicorn"
```

Debe terminar con **«Conteos idénticos al origen: N filas en M tablas»**. Si alguna tabla no coincide, el comando
lo dice y sale con error: no sigas a la fase 4 (se puede repetir el paso 3.5).

**3.6** Prueba la app por IP antes de mover el dominio: `http://IP_NUEVA/health/deep` debe responder `"estado": "ok"`, y en
`http://IP_NUEVA/templates/login.php` debe funcionar una cuenta que ya existía.

## Fase 4. Cambio de dominio

**4.1** En Cloudflare (*DNS → Records*), cambia el registro **A** de `mi-ayudante.cl` (y `www` si existe) a
`IP_NUEVA`.

**4.2** Vuelve a ejecutar el despliegue (*Run workflow*) y apruébalo. Ahora sí obtiene el certificado y el sitio
queda en HTTPS.

**4.3** Revisa en `https://mi-ayudante.cl`:

- [ ] `/health/deep` responde `"estado": "ok"`
- [ ] Una cuenta existente entra con su contraseña (y su doble factor, si lo tenía)
- [ ] Sus carreras guardadas y su resultado del test siguen ahí
- [ ] El buscador, el comparador y una descarga de malla en PDF
- [ ] El asistente responde
- [ ] El admin de Django (`/admin/`) entra
- [ ] En CloudWatch, la alarma `miayudante-monitor-sin-datos` pasa a **OK** y llega el correo

## Fase 5. Cierre

**5.1** Borra el paquete y el `.env` copiados, en el PC y en las dos EC2:

```bash
ssh -i labsuser-nueva.pem ubuntu@IP_NUEVA "rm -f traslado-*.tar.gz"
ssh -i labsuser-antigua.pem ubuntu@IP_ANTIGUA "rm -f traslado-*.tar.gz"
```

**5.2** Deja la cuenta antigua apagada, sin borrarla, hasta terminar la evaluación: es el plan de vuelta atrás.
Si algo falla en la nueva, basta con devolver el registro A de Cloudflare y los secretos `EC2_HOST` y
`EC2_SSH_KEY` a los valores antiguos (y devolver el cron del paso 2.1).

**5.3** Cambios que siguen al traslado:

- `reporte_disponibilidad --instancia` usa el ID de la EC2 nueva (`aws ec2 describe-instances`).
- La variable `MONITOR_EXTERNO` no cambia: el monitor externo consulta el dominio.
- Guarda `terraform.tfstate` de la cuenta nueva en un lugar compartido del equipo: sin él, el próximo
  `terraform apply` intentaría crear todo de nuevo.
