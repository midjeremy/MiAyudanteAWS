"""Ley N.° 21.719: una cuenta que no aceptó la versión vigente de la política no puede guardar datos nuevos.

Sí puede ejercer sus derechos (ver, descargar, corregir o borrar sus datos), cerrar sesión y aceptar
la política: esas vistas no usan este control.
"""
from rest_framework import status
from rest_framework.response import Response

from .privacidad import VERSION_POLITICA

CODIGO_SIN_CONSENTIMIENTO = 'consentimiento_requerido'


def consentimiento_vigente(usuario):
    """El consentimiento vale para la versión de la política que se aceptó."""
    return usuario.consentimientos.filter(version_politica=VERSION_POLITICA).exists()


def respuesta_sin_consentimiento():
    return Response({'error': 'Debes aceptar la política de privacidad vigente para guardar datos en tu cuenta.',
                     'codigo': CODIGO_SIN_CONSENTIMIENTO}, status=status.HTTP_403_FORBIDDEN)
