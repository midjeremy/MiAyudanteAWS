import json
import secrets
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.http import JsonResponse
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import CodigoRecuperacion

# Create your views here.

User = get_user_model()
MAX_INTENTOS_CODIGO = 5
MINUTOS_EXPIRACION = 10


def _leer_json(request):
    try:
        return json.loads(request.body.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None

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

@csrf_exempt
@require_POST
def solicitar_codigo_reset(request):
    data = _leer_json(request)
    if data is None:
        return JsonResponse({'detail': 'JSON inválido.'}, status=400)

    correo = str(data.get('correo') or data.get('email') or '').strip().lower()
    if not correo:
        return JsonResponse({'detail': 'El correo es obligatorio.'}, status=400)

    user = User.objects.filter(email__iexact=correo, is_active=True).first()

    if user:
        CodigoRecuperacion.objects.filter(user=user, usado=False).update(usado=True)

        codigo = f"{secrets.randbelow(1_000_000):06d}"

        CodigoRecuperacion.objects.create(
            user=user,
            codigo_hash=make_password(codigo),
        )

        nombre_usuario = (
            getattr(user, 'first_name', '').strip()
            or getattr(user, 'nombre', '').strip()
            or getattr(user, 'username', '').strip()
            or 'estudiante'
        )

        html_mensaje = _construir_correo_codigo_html(
            nombre=nombre_usuario,
            codigo=codigo,
            minutos=MINUTOS_EXPIRACION,
        )

        send_mail(
            subject='Código de verificación - Mi Ayudante',
            message=(
                f"Hola {nombre_usuario},\n\n"
                f"Tu código de verificación para restablecer tu contraseña en Mi Ayudante es:\n\n"
                f"    {codigo}\n\n"
                f"Este código es válido por {MINUTOS_EXPIRACION} minutos.\n\n"
                f"IMPORTANTE: Si no solicitaste este código, es posible que alguien esté intentando acceder a tu cuenta. "
                f"No compartas este código con nadie y te recomendamos cambiar tu contraseña de inmediato para proteger tu perfil."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
            html_message=html_mensaje,
        )

    return JsonResponse(
        {'detail': 'Si el correo está registrado, enviamos un código de 6 dígitos a tu bandeja de entrada.'},
        status=200,
    )


@csrf_exempt
@require_POST
def verificar_codigo_reset(request):
    data = _leer_json(request)
    if data is None:
        return JsonResponse({'detail': 'JSON inválido.'}, status=400)

    correo = str(data.get('correo') or '').strip().lower()
    codigo = str(data.get('codigo') or '').strip()

    if not correo or not codigo:
        return JsonResponse({'detail': 'Debes ingresar el correo y el código de verificación.'}, status=400)

    user = User.objects.filter(email__iexact=correo, is_active=True).first()
    registro = (
        CodigoRecuperacion.objects.filter(user=user, usado=False)
        .order_by('-creado_en')
        .first()
        if user
        else None
    )

    if registro is None:
        return JsonResponse({'detail': 'No hay un código activo. Solicita uno nuevo.'}, status=400)

    if registro.esta_expirado(MINUTOS_EXPIRACION):
        registro.usado = True
        registro.save(update_fields=['usado'])
        return JsonResponse({'detail': 'El código ha expirado. Solicita uno nuevo.'}, status=400)

    if registro.intentos >= MAX_INTENTOS_CODIGO:
        registro.usado = True
        registro.save(update_fields=['usado'])
        return JsonResponse({'detail': 'Superaste el máximo de intentos. Solicita un nuevo código.'}, status=400)

    if not check_password(codigo, registro.codigo_hash):
        registro.intentos += 1
        registro.save(update_fields=['intentos'])
        restantes = MAX_INTENTOS_CODIGO - registro.intentos
        if restantes <= 0:
            registro.usado = True
            registro.save(update_fields=['usado'])
            return JsonResponse({'detail': 'Código incorrecto. Se agotaron los intentos; solicita uno nuevo.'}, status=400)
        return JsonResponse({'detail': f'Código incorrecto. Te quedan {restantes} intentos.'}, status=400)

    return JsonResponse({'detail': 'Código verificado correctamente.'}, status=200)


@csrf_exempt
@require_POST
def confirmar_reset_password(request):
    data = _leer_json(request)
    if data is None:
        return JsonResponse({'detail': 'JSON inválido.'}, status=400)

    correo = str(data.get('correo') or '').strip().lower()
    codigo = str(data.get('codigo') or '').strip()
    nueva_password = str(data.get('password') or '')

    if not correo or not codigo or not nueva_password:
        return JsonResponse({'detail': 'Faltan datos obligatorios.'}, status=400)

    user = User.objects.filter(email__iexact=correo, is_active=True).first()
    registro = (
        CodigoRecuperacion.objects.filter(user=user, usado=False)
        .order_by('-creado_en')
        .first()
        if user
        else None
    )

    if (
        registro is None
        or registro.esta_expirado(MINUTOS_EXPIRACION)
        or registro.intentos >= MAX_INTENTOS_CODIGO
        or not check_password(codigo, registro.codigo_hash)
    ):
        return JsonResponse({'detail': 'El código no es válido o ya expiró. Inicia el proceso nuevamente.'}, status=400)

    try:
        validate_password(nueva_password, user=user)
    except ValidationError as exc:
        return JsonResponse({'detail': ' '.join(exc.messages)}, status=400)

    user.set_password(nueva_password)
    user.save()

    # Marcar el código como consumido para que no pueda reutilizarse
    registro.usado = True
    registro.save(update_fields=['usado'])

    return JsonResponse({'detail': 'Contraseña actualizada correctamente.'}, status=200)