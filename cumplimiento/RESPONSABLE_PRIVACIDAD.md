# Responsable de privacidad

Persona del equipo que atiende `privacidad@mi-ayudante.cl` y vela por que Mi Ayudante cumpla la Ley N.° 21.719.
La ley no obliga a un proyecto de este tamaño a nombrar un delegado de protección de datos, pero sí a responder
los derechos de los titulares en plazo y a notificar las brechas, así que alguien tiene que ser el dueño.

## Designación

| Rol | Persona | Desde |
|---|---|---|
| Responsable de privacidad | Líder Cloud del equipo | 18/12/2026 |
| Suplente (vacaciones, ausencias) | Jefe/a de proyecto | 18/12/2026 |

La designación la acordó el equipo el 18/12/2026. Aquí se anota el rol y no el nombre porque el repositorio es
público; quién ocupa cada rol consta en el acta del equipo. Si cambia, se actualiza esta tabla y el acceso
al buzón.

## Qué hace

1. **Revisa el buzón** `privacidad@mi-ayudante.cl` al menos dos veces por semana.
2. **Responde las solicitudes** de acceso, rectificación, supresión, oposición, portabilidad y bloqueo en un máximo
   de **30 días corridos** (prorrogable una vez por 30 días, avisando antes a la persona), con el procedimiento del
   [runbook 11](../infraestructura_aws/RUNBOOKS.md#11-solicitudes-de-la-ley-21719). Anota cada solicitud en el
   registro de abajo.
3. **Coordina la respuesta a una brecha** con el/la jefe/a de proyecto: decide si hay que notificar a la Agencia y a las
   personas, y redacta los avisos ([runbook 11](../infraestructura_aws/RUNBOOKS.md#11-solicitudes-de-la-ley-21719)).
4. **Mantiene al día** la política de privacidad (`frontend/templates/privacidad.php`), el
   [registro de tratamiento](REGISTRO_TRATAMIENTO.md) y la [lista de encargados](ENCARGADOS.md). Revisa los PR
   que agregan datos personales nuevos o un proveedor nuevo.
5. **Revisa cada semestre** que los plazos de conservación se cumplan (purga de cuentas, rotación de logs,
   respaldos).

## Acceso que necesita

- El buzón `privacidad@mi-ayudante.cl` (y el suplente).
- Una cuenta staff del admin de Django **con doble factor**, para verificar y eliminar cuentas.
- Acceso a AWS y a la EC2, que ya tiene como Líder Cloud: así contiene una brecha sin esperar a otra persona.
- El suplente necesita el buzón y la cuenta staff, no AWS.

## Registro de solicitudes

Sin datos de más: basta con la fecha, el tipo y el resultado. No se copia aquí el correo de la persona (el
repositorio es público). El detalle queda en el buzón.

| N.° | Recibida | Tipo | Respondida | Resultado |
|---|---|---|---|---|
| | | | | |
