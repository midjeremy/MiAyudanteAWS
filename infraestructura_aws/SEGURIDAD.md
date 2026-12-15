# Seguridad de la infraestructura

Qué protege cada pieza y qué tiene que hacer el equipo en AWS para activarla. Lo que va en el repositorio se
aplica solo en el siguiente despliegue; lo marcado como **acción del equipo** requiere a alguien con acceso.

## Lo que aplica el despliegue (GitHub Actions)

| Control | Dónde | Efecto |
|---|---|---|
| Cabeceras HTTP (CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, HSTS) | `servidor/nginx-miayudante-cabeceras-*.conf` | El navegador bloquea scripts inyectados, el sitio no se puede incrustar en otro y solo se usa HTTPS |
| Cookie de sesión PHP con `Secure`, `HttpOnly`, `SameSite=Lax` y modo estricto | `servidor/nginx-miayudante-https.conf` | La sesión no viaja sin cifrar ni se envía desde otros sitios |
| Límite de 5 intentos por minuto en `/admin/login/` (respuesta 429) | `servidor/nginx-miayudante-app.conf` | Frena la fuerza bruta antes de llegar a Django |
| Bloqueo de 15 minutos tras 5 claves erróneas por IP, y código del doble factor en el login del admin | `backend_api/usuarios/admin_seguridad.py` | Un staff con doble factor activo no entra solo con la contraseña |
| Conexión a RDS cifrada (`DB_SSLMODE=require`) | deploy, `.env` | Los datos entre la EC2 y la base viajan por TLS |
| Si certbot falla se mantiene el certificado vigente; si no hay ninguno el despliegue termina en error | deploy | El sitio no vuelve a HTTP sin que nadie lo note |
| Prueba de humo y vuelta al commit anterior si falla | `servidor/prueba_humo.sh`, deploy | Un despliegue roto no queda en producción |

## Acciones del equipo

1. **Exigir doble factor a todo el staff del admin.** Activar el doble factor en cada cuenta staff (Perfil >
   Seguridad) y después agregar `ADMIN_EXIGIR_2FA=True` al `.env` de la EC2 y reiniciar Gunicorn. Desde ese
   momento, un staff sin doble factor no puede entrar al admin.
2. **`terraform apply`** (aplicado el 14/12/2026; `terraform plan` sin cambios): IMDSv2 obligatorio en la EC2,
   cifrado por defecto de EBS, bloqueo de acceso público del bucket y protección contra borrado de RDS (con
   snapshot final). Antes de cada apply, revisar con `terraform plan` que no aparezca ningún `must be replaced`.
   - Para un `terraform destroy` planificado: `terraform apply -var proteger_base=false` y luego el destroy.
3. **Estado remoto de Terraform:** el tfstate vive en S3 (`backend.tf`, migrado el 14/12/2026). Quien vaya a
   usar Terraform ejecuta `terraform init`, copia `terraform.tfvars.ejemplo` como `terraform.tfvars` y pasa la
   contraseña con `-var "db_password=..."`.
4. **Opcionales:**
   - Presupuesto: activo desde el 14/12/2026 (`presupuesto_mensual_usd = 50` en `terraform.tfvars`).
   - AMI antes de cada despliegue: activa desde el 14/12/2026 (variable de GitHub `AMI_PREVIA=true`). Guarda
     las 2 últimas imágenes y borra las anteriores con sus snapshots.
   - Auditoría (`activar_cloudtrail = true`): el Learner Lab la bloquea con una política de la organización
     (denegación explícita en S3 al crear el bucket de auditoría). Queda lista para una cuenta real.
5. **SSH:** sigue abierto a Internet porque los runners de GitHub Actions cambian de IP; solo entra con la
   llave. Para cerrarlo, `-var 'ssh_cidrs=["IP_DEL_EQUIPO/32"]'` y desplegar con un runner propio.

## Disco de la EC2

El volumen raíz actual se creó sin cifrar y cifrarlo en el lugar obliga a reemplazar la instancia. Con el
cifrado por defecto activo, basta con lanzar la EC2 nueva desde una AMI (o recrearla en un traslado) para que el
disco quede cifrado.
