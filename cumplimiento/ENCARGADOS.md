# Encargados del tratamiento y transferencia internacional

Proveedores que tratan datos personales por cuenta de Mi Ayudante (Ley N.° 21.719). Todos están fuera de Chile
(Estados Unidos o la Unión Europea), así que cada uno es además una **transferencia internacional de datos**. Para cada uno se registra qué datos
recibe, qué contrato lo cubre y qué falta.

## Resumen

| Encargado | Qué hace | Datos que recibe | Contrato | Estado |
|---|---|---|---|---|
| Amazon Web Services | Aloja la EC2, la base RDS, S3 y los respaldos (`us-east-1`) | Todos los de la base, logs y respaldos | AWS Customer Agreement + AWS Data Processing Addendum (DPA), con cláusulas contractuales tipo | **Limitación aceptada:** el DPA se aplica solo a toda cuenta de AWS, pero la del Learner Lab es de AWS Academy; queda a nombre del equipo al trasladar a una cuenta propia |
| OpenAI | Genera las respuestas del asistente (`gpt-4o-mini`) | Texto de los mensajes y del historial de la conversación, sin identificar a la persona | Términos de la API + Data Processing Addendum de OpenAI | **Cubierto** desde el 17/12/2026 (DPA firmado por ambas partes) |
| Brevo (Sendinblue SAS) | Envía los correos de recuperación de contraseña por SMTP (`smtp-relay.brevo.com`) | Correo, nombre y código de un solo uso | Términos de uso de Brevo, que incluyen su Data Processing Agreement (RGPD) | **Cubierto** desde que el deploy usa sus credenciales SMTP (reemplaza a Gmail) |
| Cloudflare | Recibe los correos a `privacidad@`, `contacto@` y `alertas@` (Email Routing) y los reenvía | Correo, nombre y lo que la persona escriba | Términos de Cloudflare + Customer DPA, que se aplica solo a toda cuenta | **Cubierto** (aceptar el DPA en el panel si lo pide) |
| Google (Gmail) | Buzón donde llegan los correos reenviados por Cloudflare | Lo mismo que Cloudflare | Términos de una cuenta personal de Gmail, **sin** acuerdo de encargado | **Limitación aceptada** (18/12/2026): volumen mínimo y borrado tras responder (ver abajo) |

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
- **Contrato:** **Data Processing Addendum** de OpenAI (v.010126) firmado el **17/12/2026** por ambas partes
  (DocuSign), con OpenAI OpCo, LLC, porque el cliente no está en el Espacio Económico Europeo. Lo firmó la persona
  con el rol de Product Owner, dueña de la organización de OpenAI que emite `OPENAI_API_KEY`.
- **Dónde está la copia:** en la carpeta del informe, no en este repositorio (tiene datos de quien firma).
- **Pendiente opcional:** pedir *Zero Data Retention* si la organización es elegible, para que no se guarden ni los
  30 días.

## Brevo (correo saliente)

- **Qué se envía:** el correo y el nombre de la persona, y un código de un solo uso, cuando pide recuperar la
  contraseña (`backend_api/Recuperacion_email/views.py`). También los avisos internos a `alertas@`.
- **Contrato:** Sendinblue SAS (París, Francia). Su *Data Processing Agreement* forma parte de los términos de uso
  y cumple el RGPD de la Unión Europea, que exige lo mismo que la lista de arriba. Guardar una copia del DPA vigente
  (sitio legal de Brevo) en la carpeta del informe.
- **Por qué Brevo:** la cuenta personal de Gmail que se usaba antes no tiene acuerdo de encargado, Amazon SES está
  restringido en el Learner Lab y Brevo es gratis hasta 300 correos al día.
- **Configuración** (la hace quien administra Cloudflare y GitHub):
  1. Crear la cuenta de Brevo del proyecto y, en *Senders, Domains*, agregar `mi-ayudante.cl`.
  2. Copiar en Cloudflare › DNS los registros que entrega Brevo (código de verificación TXT y los DKIM), en modo
     *DNS only*. Agregar el remitente `alertas@mi-ayudante.cl`.
  3. En *SMTP & API* generar una clave SMTP.
  4. En GitHub › Settings › Secrets and variables › Actions: variable `SMTP_HOST` = `smtp-relay.brevo.com`;
     secretos `SMTP_USUARIO` = el login SMTP que muestra Brevo y `SMTP_CLAVE` = la clave SMTP.
  5. Desplegar y probar en la EC2: `../venv/bin/python manage.py probar_correo`.
  6. Revocar la contraseña de aplicación de Gmail que se usaba antes.

## Cloudflare y el buzón de entrada

- Cloudflare Email Routing recibe lo que llega a `@mi-ayudante.cl` y lo reenvía a un buzón de Gmail. Cloudflare
  queda cubierto por su DPA; el buzón de Gmail personal no.
- **Decisión (18/12/2026): limitación aceptada.** Por el buzón solo pasan solicitudes de derechos y avisos, con un
  volumen mínimo. Cambiar los registros MX antes de la defensa arriesga cortar el correo de alarmas (`alertas@`).
- **Medidas que compensan:**
  - la persona responsable de privacidad borra del buzón cada solicitud apenas la responde y la anota en su registro;
  - la cuenta de Gmail que recibe el reenvío debe tener la verificación en dos pasos activada;
  - los correos con códigos de recuperación salen por Brevo directo a cada persona y no pasan por ese buzón.
- **Cómo cerrarla en una operación real:** mover el buzón a uno con acuerdo de encargado, por ejemplo Google
  Workspace con el dominio (incluye el *Cloud Data Processing Addendum*) o Zoho Mail, y probar después la
  suscripción de las alarmas a `alertas@`.

## Registro de cambios

| Fecha | Cambio |
|---|---|
| 17/12/2026 | Primera versión: AWS, OpenAI y Google identificados; DPA de OpenAI y correo con DPA pendientes. |
| 18/12/2026 | Correo saliente de Gmail a Brevo (con DPA); se agregan Cloudflare y el buzón de entrada; AWS como limitación aceptada del Learner Lab. |
| 18/12/2026 | DPA de OpenAI firmado (vigente desde el 17/12/2026): OpenAI pasa a «Cubierto». |
| 18/12/2026 | Buzón de entrada en Gmail como limitación aceptada, con medidas que compensan. |
