"""Revocación de JWT al cerrar sesión (ISO/IEC 27002, control de acceso).

Un JWT de acceso es válido hasta que vence (1 hora): sin revocación, cerrar sesión no lo invalidaba. Al cerrar
sesión, el token de refresco pasa a la lista negra de simplejwt (tabla token_blacklist) y el identificador (jti) del
token de acceso se guarda en la caché compartida (PostgreSQL) hasta su vencimiento, por lo que deja de servir en todos
los workers de Gunicorn.
"""
import time

from django.conf import settings
from django.core.cache import cache
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

PREFIJO = 'jwt_revocado:'
# Sesiones de una cuenta cerradas en bloque (p. ej. al restablecer la contraseña): instante del cierre
PREFIJO_USUARIO = 'jwt_revocado_usuario:'


def revocar_acceso(token):
    """Invalida un token de acceso hasta su vencimiento."""
    jti, vence = token.get('jti'), token.get('exp')
    if not jti or not vence:
        return
    restante = int(vence - time.time()) + 1
    if restante > 0:
        cache.set(PREFIJO + str(jti), True, timeout=restante)


def revocar_sesiones_usuario(usuario):
    """Cierra todas las sesiones abiertas de una cuenta.

    Los tokens de refresco emitidos pasan a la lista negra. Los de acceso no se pueden listar (no se guardan),
    así que se anota el instante del cierre: los emitidos antes dejan de servir hasta que vence el último posible.
    """
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    for pendiente in OutstandingToken.objects.filter(user=usuario).exclude(blacklistedtoken__isnull=False):
        BlacklistedToken.objects.get_or_create(token=pendiente)
    vigencia = int(settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME'].total_seconds()) + 60
    cache.set(PREFIJO_USUARIO + str(usuario.pk), int(time.time()), timeout=vigencia)


def acceso_revocado(token):
    if token.get('jti') and cache.get(PREFIJO + str(token['jti'])) is not None:
        return True
    cierre = cache.get(PREFIJO_USUARIO + str(token.get('user_id')))
    # iat tiene precisión de segundos: un token emitido en el mismo segundo del cierre también se rechaza
    return cierre is not None and int(token.get('iat') or 0) <= cierre


class JWTConRevocacion(JWTAuthentication):
    """JWTAuthentication que además rechaza los tokens de acceso de una sesión cerrada."""

    def get_validated_token(self, raw_token):
        token = super().get_validated_token(raw_token)
        if acceso_revocado(token):
            raise InvalidToken('La sesión fue cerrada. Inicia sesión de nuevo.')
        return token


try:  # Swagger: el mismo esquema Bearer JWT que simplejwt, para la clase propia
    from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme

    class JWTConRevocacionScheme(SimpleJWTScheme):
        target_class = 'usuarios.autenticacion.JWTConRevocacion'
except ImportError:  # pragma: no cover
    pass
