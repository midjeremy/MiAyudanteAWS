# Encargados del tratamiento y transferencia internacional

Proveedores que tratan datos personales por cuenta de Mi Ayudante (Ley N.° 21.719). Todos están en Estados Unidos,
así que cada uno es además una **transferencia internacional de datos**. Para cada uno se registra qué datos
recibe, qué contrato lo cubre y qué falta.

## Resumen

| Encargado | Qué hace | Datos que recibe | Contrato | Estado |
|---|---|---|---|---|
| Amazon Web Services | Aloja la EC2, la base RDS, S3 y los respaldos (`us-east-1`) | Todos los de la base, logs y respaldos | AWS Customer Agreement + AWS Data Processing Addendum (DPA), con cláusulas contractuales tipo | **Parcial:** la cuenta del Learner Lab es de AWS Academy, no del equipo |
| OpenAI | Genera las respuestas del asistente (`gpt-4o-mini`) | Texto de los mensajes y del historial de la conversación, sin identificar a la persona | Términos de la API + Data Processing Addendum de OpenAI | **Pendiente:** firmar el DPA desde la cuenta dueña de la clave |
| Google (Gmail) | Envía los correos de recuperación de contraseña por SMTP | Correo, nombre y código de un solo uso | Términos de una cuenta personal de Gmail, **sin** acuerdo de encargado | **Brecha:** hay que migrar a un servicio con DPA |

## Qué tiene que cubrir el contrato con cada encargado

Antes de dar por cubierto a un proveedor, revisar que su contrato o DPA diga:

- [ ] objeto, duración y finalidad del tratamiento, tipos de datos y categorías de titulares;
- [ ] que trata los datos **solo según nuestras instrucciones** y no para fines propios;
- [ ] deber de confidencialidad de su personal;
- [ ] medidas de seguridad;
- [ ] que solo usa **subencargados** con aviso y con las mismas obligaciones;
- [ ] que nos ayuda a responder los derechos de los titulares;
- [ ] que nos **avisa de una brecha** sin demora;
- [ ] que **devuelve o borra** los datos al terminar el servicio;
- [ ] garantías para la **transferencia internacional** (cláusulas contractuales tipo u otra garantía que la ley
  acepte). Cuando la Agencia de Protección de Datos Personales publique sus modelos de cláusulas, comparar el DPA
  con ellos.

## Amazon Web Services

- **Contrato:** el AWS Data Processing Addendum forma parte de los *AWS Service Terms* y se aplica
  automáticamente a toda cuenta. Incluye cláusulas contractuales tipo para transferencias internacionales.
- **Situación actual:** el sitio corre en una cuenta de **AWS Academy Learner Lab**. El cliente de AWS es AWS
  Academy (y la institución), no el equipo. Para el proyecto de título se deja documentado así; para operar con
  usuarios reales fuera del curso hay que trasladar a una cuenta propia ([TRASLADO.md](../infraestructura_aws/TRASLADO.md)),
  donde el DPA queda a nombre del responsable.
- **Ubicación:** `us-east-1` (Virginia). En una cuenta propia se puede evaluar `sa-east-1` (São Paulo), que sigue
  siendo transferencia internacional pero más cercana.
- **Evidencia:** descargar el DPA vigente desde *AWS Artifact › Agreements* en la cuenta propia y guardarlo en la
  carpeta del informe.

## OpenAI

- **Qué se envía:** el mensaje y el historial de la conversación (`backend_api/chatbot/services.py`). El endpoint
  es público y no agrega nombre, correo ni identificador de cuenta. Mi Ayudante no guarda los mensajes.
- **Qué hace OpenAI con ellos (API):** no los usa para entrenar modelos y puede conservarlos hasta 30 días para
  detectar abusos, después los borra.
- **Acción del equipo:**
  1. Quien es dueño de la organización de OpenAI que emite `OPENAI_API_KEY` firma el **Data Processing
     Addendum** desde el sitio de OpenAI (formulario en línea).
  2. Guardar la copia firmada en la carpeta del informe y anotar aquí la fecha.
  3. Opcional: pedir *Zero Data Retention* si la organización es elegible, para que no se guarden ni los 30 días.

## Google (Gmail)

- **Qué se envía:** el correo y el nombre de la persona, y un código de un solo uso, cuando pide recuperar la
  contraseña (`backend_api/Recuperacion_email/views.py`, `SMTP_HOST` por defecto `smtp.gmail.com`).
- **Problema:** una cuenta personal de Gmail con contraseña de aplicación no tiene acuerdo de encargado. Google
  actúa con sus términos de consumidor.
- **Opciones, de mejor a peor:**
  1. **Amazon SES** en una cuenta propia: queda bajo el mismo DPA de AWS y no suma un encargado. En el Learner Lab
     SES suele estar restringido, por eso hoy se usa Gmail.
  2. **Google Workspace** con el dominio `mi-ayudante.cl`: incluye el *Cloud Data Processing Addendum*.
  3. Otro proveedor de correo transaccional que ofrezca DPA.
- Basta con cambiar `SMTP_HOST`, `SMTP_USUARIO` y `SMTP_CLAVE` (secretos de GitHub) y probar con
  `manage.py probar_correo`.

## Registro de cambios

| Fecha | Cambio |
|---|---|
| 17/12/2026 | Primera versión: AWS, OpenAI y Google identificados; DPA de OpenAI y correo con DPA pendientes. |
