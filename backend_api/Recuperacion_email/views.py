import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.html import escape
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from usuarios.autenticacion import revocar_sesiones_usuario

from . import documentacion as doc
from .models import CodigoRecuperacion

logger = logging.getLogger(__name__)

User = get_user_model()
MAX_INTENTOS_CODIGO = 5
MINUTOS_EXPIRACION = 10
# Por cuenta, además del límite por IP: alguien que cambia de IP tampoco puede llenar la bandeja de la víctima
# ni pedir códigos sin fin para adivinar uno (5 códigos x 5 intentos por hora = 25 de 1.000.000 posibles)
SEGUNDOS_ENTRE_CODIGOS = 60
MAX_CODIGOS_POR_HORA = 5

# Mismo mensaje para todo código que no sirve (no existe, incorrecto, vencido o sin intentos):
# así la respuesta no revela si el correo tiene una cuenta
CODIGO_NO_VALIDO = 'El código no es válido o ya expiró. Revisa el código o solicita uno nuevo.'


def _construir_correo_codigo_html(nombre: str, codigo: str, minutos: int) -> str:
    nombre_seguro = escape(nombre or 'estudiante')
    codigo_seguro = escape(codigo)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Código de verificación - Mi Ayudante</title>
</head>
<body style="margin: 0; padding: 0; background-color: #f4f6f9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;">
    <!-- Texto de vista previa en bandeja de entrada -->
    <div style="display: none; max-height: 0; overflow: hidden; opacity: 0;">
        Tu código de verificación de Mi Ayudante es {codigo_seguro}. Válido por {minutos} minutos.
    </div>

    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color: #f4f6f9; padding: 32px 16px;">
        <tr>
            <td align="center">
                <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width: 520px; background-color: #ffffff; border-radius: 14px; border: 1px solid #e2e8f0; overflow: hidden;">
                    
                    <!-- ENCABEZADO DE MARCA -->
                    <tr>
                        <td style="background-color: #0f172a; padding: 24px 32px; text-align: left;">
                            <table role="presentation" cellpadding="0" cellspacing="0" border="0">
                                <tr>
                                    <td style="font-size: 26px; padding-right: 12px; vertical-align: middle;">🎓</td>
                                    <td style="vertical-align: middle;">
                                        <div style="color: #ffffff; font-size: 18px; font-weight: 700; line-height: 1.2;">
                                            Mi Ayudante
                                        </div>
                                        <div style="color: #cbd5e1; font-size: 12px; margin-top: 2px;">
                                            Tu futuro, nuestra guía
                                        </div>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>

                    <!-- CUERPO DEL MENSAJE -->
                    <tr>
                        <td style="padding: 32px; color: #1e293b;">
                            <h1 style="margin: 0 0 14px; font-size: 20px; font-weight: 700; color: #0f172a;">
                                Código de verificación
                            </h1>

                            <p style="margin: 0 0 14px; font-size: 15px; line-height: 1.6; color: #334155;">
                                Hola <strong>{nombre_seguro}</strong>,
                            </p>

                            <p style="margin: 0 0 24px; font-size: 15px; line-height: 1.6; color: #334155;">
                                Recibimos una solicitud para restablecer la contraseña de tu cuenta en <strong>Mi Ayudante</strong>. Ingresa el siguiente código en la pantalla de recuperación para continuar:
                            </p>

                            <!-- CAJA DEL CÓDIGO OTP -->
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin: 0 0 24px;">
                                <tr>
                                    <td align="center" style="background-color: #eef2ff; border: 1px solid #c7d2fe; border-radius: 10px; padding: 20px 16px;">
                                        <span style="font-family: 'Courier New', Courier, monospace; font-size: 32px; font-weight: 700; letter-spacing: 8px; color: #3730a3; display: inline-block;">
                                            {codigo_seguro}
                                        </span>
                                    </td>
                                </tr>
                            </table>

                            <p style="margin: 0 0 20px; font-size: 14px; line-height: 1.5; color: #475569;">
                                Este código expirará en <strong>{minutos} minutos</strong> y admite un máximo de <strong>{MAX_INTENTOS_CODIGO} intentos</strong>.
                            </p>

                            <!-- ALERTA DE SEGURIDAD -->
                            <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin: 24px 0 0;">
                                <tr>
                                    <td style="background-color: #fffbeb; border: 1px solid #fde68a; border-left: 4px solid #f59e0b; border-radius: 8px; padding: 14px 16px;">
                                        <p style="margin: 0 0 6px; font-size: 13px; font-weight: 700; color: #92400e;">
                                            ⚠️ ¿No solicitaste este código?
                                        </p>
                                        <p style="margin: 0; font-size: 13px; line-height: 1.5; color: #78350f;">
                                            Si no pediste restablecer tu contraseña, es posible que alguien esté intentando acceder a tu cuenta. <strong>No compartas este código con nadie</strong> y te recomendamos cambiar tu contraseña de inmediato para proteger tu perfil.
                                        </p>
                                    </td>
                                </tr>
                            </table>
                        </td>
                    </tr>

                    <!-- PIE DE PÁGINA -->
                    <tr>
                        <td style="background-color: #f8fafc; padding: 18px 32px; border-top: 1px solid #e2e8f0; text-align: center;">
                            <p style="margin: 0 0 4px; font-size: 12px; font-weight: 600; color: #64748b;">
                                Mi Ayudante · Orientación Vocacional y Educación Superior
                            </p>
                            <p style="margin: 0; font-size: 11px; color: #94a3b8;">
                                Este es un mensaje automático, por favor no respondas a este correo.
                            </p>
                        </td>
                    </tr>

                </table>
            </td>
        </tr>
    </table>
</body>
</html>"""


def _datos(request):
    return request.data if isinstance(request.data, dict) else {}


def _correo(datos):
    return str(datos.get('correo') or datos.get('email') or '').strip().lower()


def _nombre(user):
    return (
        (getattr(user, 'first_name', '') or '').strip()
        or (getattr(user, 'username', '') or '').strip()
        or 'estudiante'
    )


def _puede_recibir_codigo(user):
    """Límite por cuenta: un código por minuto y como máximo MAX_CODIGOS_POR_HORA por hora."""
    ahora = timezone.now()
    recientes = CodigoRecuperacion.objects.filter(user=user, creado_en__gte=ahora - timedelta(hours=1))
    if recientes.count() >= MAX_CODIGOS_POR_HORA:
        return False
    return not recientes.filter(creado_en__gte=ahora - timedelta(seconds=SEGUNDOS_ENTRE_CODIGOS)).exists()


def _codigo_vigente(correo, codigo):
    """Devuelve el registro (bloqueado) si el código es correcto; si no, suma el intento y devuelve None.

    Se usa en verificar y en confirmar: los dos cuentan intentos, así que el límite de 5 no se puede saltar
    probando códigos directamente en el paso de confirmar. Debe llamarse dentro de transaction.atomic().
    """
    user = User.objects.filter(email__iexact=correo, is_active=True).first() if correo else None
    if user is None or not codigo:
        return None
    # select_for_update: dos peticiones simultáneas no pueden gastar el mismo intento dos veces
    registro = (CodigoRecuperacion.objects.select_for_update()
                .filter(user=user, usado=False).order_by('-creado_en').first())
    if registro is None:
        return None
    if registro.esta_expirado(MINUTOS_EXPIRACION) or registro.intentos >= MAX_INTENTOS_CODIGO:
        registro.usado = True
        registro.save(update_fields=['usado'])
        return None
    if not check_password(codigo, registro.codigo_hash):
        registro.intentos += 1
        registro.usado = registro.intentos >= MAX_INTENTOS_CODIGO
        registro.save(update_fields=['intentos', 'usado'])
        return None
    return registro


def _avisar_cambio(user):
    """Aviso de seguridad tras el cambio: si no fue la persona, se entera. Un fallo del correo no lo deshace."""
    try:
        send_mail(
            subject='Tu contraseña de Mi Ayudante fue cambiada',
            message=(
                f"Hola {_nombre(user)},\n\n"
                "La contraseña de tu cuenta en Mi Ayudante se acaba de cambiar con un código de recuperación. "
                "Por seguridad cerramos todas tus sesiones abiertas.\n\n"
                "Si no fuiste tú, recupera tu cuenta de inmediato desde «¿Olvidaste tu contraseña?» y activa el "
                "doble factor en Seguridad."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception('No se pudo enviar el aviso de cambio de contraseña')


class RecuperacionView(APIView):
    """Sin sesión: no se intenta autenticar (un token vencido en la cabecera no debe dar 401)."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]


class SolicitarCodigoView(RecuperacionView):
    throttle_scope = 'recuperacion'

    @doc.SOLICITAR
    def post(self, request):
        correo = _correo(_datos(request))
        if not correo:
            return Response({'detail': 'El correo es obligatorio.'}, status=status.HTTP_400_BAD_REQUEST)

        codigo = f"{secrets.randbelow(1_000_000):06d}"
        # El hash se calcula siempre (cuesta unos cientos de ms): así el tiempo de respuesta no delata
        # si el correo tiene cuenta
        codigo_hash = make_password(codigo)
        user = User.objects.filter(email__iexact=correo, is_active=True).first()

        if user and _puede_recibir_codigo(user):
            CodigoRecuperacion.objects.filter(user=user, usado=False).update(usado=True)
            CodigoRecuperacion.objects.create(user=user, codigo_hash=codigo_hash)
            nombre_usuario = _nombre(user)
            try:
                send_mail(
                    subject='Código de verificación - Mi Ayudante',
                    message=(
                        f"Hola {nombre_usuario},\n\n"
                        f"Tu código de verificación para restablecer tu contraseña en Mi Ayudante es:\n\n"
                        f"    {codigo}\n\n"
                        f"Este código es válido por {MINUTOS_EXPIRACION} minutos.\n\n"
                        f"IMPORTANTE: Si no solicitaste este código, es posible que alguien esté intentando acceder "
                        f"a tu cuenta. No compartas este código con nadie y te recomendamos cambiar tu contraseña "
                        f"de inmediato para proteger tu perfil."
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                    html_message=_construir_correo_codigo_html(
                        nombre=nombre_usuario, codigo=codigo, minutos=MINUTOS_EXPIRACION),
                )
            except Exception:
                # Un 500 solo cuando la cuenta existe revelaría qué correos están registrados
                logger.exception('No se pudo enviar el código de recuperación')

        return Response(
            {'detail': 'Si el correo está registrado, enviamos un código de 6 dígitos a tu bandeja de entrada.'},
            status=status.HTTP_200_OK,
        )


class VerificarCodigoView(RecuperacionView):
    # Mismo límite que los códigos del doble factor: 6 dígitos se adivinan probando
    throttle_scope = 'auth_2fa'

    @doc.VERIFICAR
    def post(self, request):
        datos = _datos(request)
        correo, codigo = _correo(datos), str(datos.get('codigo') or '').strip()
        if not correo or not codigo:
            return Response({'detail': 'Debes ingresar el correo y el código de verificación.'},
                            status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            registro = _codigo_vigente(correo, codigo)
        if registro is None:
            return Response({'detail': CODIGO_NO_VALIDO}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'detail': 'Código verificado correctamente.'}, status=status.HTTP_200_OK)


class ConfirmarCambioView(RecuperacionView):
    throttle_scope = 'auth_2fa'

    @doc.CONFIRMAR
    def post(self, request):
        datos = _datos(request)
        correo, codigo = _correo(datos), str(datos.get('codigo') or '').strip()
        nueva_password = str(datos.get('password') or '')
        if not correo or not codigo or not nueva_password:
            return Response({'detail': 'Faltan datos obligatorios.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            registro = _codigo_vigente(correo, codigo)
            if registro is None:
                return Response({'detail': CODIGO_NO_VALIDO}, status=status.HTTP_400_BAD_REQUEST)
            user = registro.user
            try:
                validate_password(nueva_password, user=user)
            except ValidationError as exc:
                # El código sigue sirviendo: la persona solo tiene que elegir otra contraseña
                return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
            user.set_password(nueva_password)
            user.save(update_fields=['password'])
            registro.usado = True
            registro.save(update_fields=['usado'])
            # Quien tenía la sesión abierta (por ejemplo, quien robó la contraseña anterior) queda fuera
            revocar_sesiones_usuario(user)

        _avisar_cambio(user)
        return Response({'detail': 'Contraseña actualizada correctamente.'}, status=status.HTTP_200_OK)
