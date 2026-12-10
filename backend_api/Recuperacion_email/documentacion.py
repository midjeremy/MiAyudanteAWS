"""Esquemas OpenAPI de la recuperación de contraseña por correo (Swagger en /api/v1/docs/)."""
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers

ETIQUETA = 'Recuperar contraseña'

Detalle = inline_serializer('DetalleRecuperacion', {'detail': serializers.CharField()})
Correo = inline_serializer('SolicitudRecuperacion', {'correo': serializers.EmailField()})
CorreoCodigo = inline_serializer('VerificacionRecuperacion', {
    'correo': serializers.EmailField(),
    'codigo': serializers.CharField(help_text='Código de 6 dígitos enviado por correo (10 minutos, 5 intentos)'),
})

SOLICITAR = extend_schema(
    tags=[ETIQUETA], summary='Enviar un código de recuperación al correo', operation_id='auth_recuperar_solicitar',
    description='Responde lo mismo exista o no la cuenta. Límite: 3 por minuto por IP; por cuenta, un código por '
                'minuto y 5 por hora.',
    request=Correo, responses={200: Detalle, 400: Detalle, 429: Detalle},
)
VERIFICAR = extend_schema(
    tags=[ETIQUETA], summary='Comprobar el código de recuperación', operation_id='auth_recuperar_verificar',
    description='Cada código fallido cuenta como intento (máximo 5). No consume el código.',
    request=CorreoCodigo, responses={200: Detalle, 400: Detalle, 429: Detalle},
)
CONFIRMAR = extend_schema(
    tags=[ETIQUETA], summary='Fijar la nueva contraseña con el código', operation_id='auth_recuperar_confirmar',
    description='Consume el código, cierra todas las sesiones abiertas de la cuenta y avisa por correo. '
                'Un código fallido también cuenta como intento.',
    request=inline_serializer('ConfirmacionRecuperacion', {
        'correo': serializers.EmailField(), 'codigo': serializers.CharField(), 'password': serializers.CharField(),
    }),
    responses={200: Detalle, 400: Detalle, 429: Detalle},
)
