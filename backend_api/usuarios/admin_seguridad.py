"""Login del admin de Django con doble factor y límite de intentos (ISO 27002 A.5.15, A.8.5).

El admin está publicado en /admin/ y da acceso a todo el catálogo y a las cuentas. Por eso:
- Si la cuenta tiene activo el doble factor (el mismo TOTP de la app), el admin pide el código de 6 dígitos
  o un código de recuperación, además de la contraseña.
- Con ADMIN_EXIGIR_2FA=True en el .env, una cuenta de staff sin doble factor no puede entrar al admin: primero
  debe activarlo en su perfil del sitio.
- Tras MAX_FALLIDOS intentos fallidos desde una IP, el login se bloquea VENTANA_BLOQUEO segundos. Nginx agrega
  otro límite por IP antes de llegar a Django (nginx-miayudante-app.conf).
"""
from django import forms
from django.conf import settings
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError

from .doble_factor import verificar_codigo
from .models import SegundoFactor

MAX_FALLIDOS = 5
VENTANA_BLOQUEO = 15 * 60


def ip_del_cliente(request):
    """IP del visitante. Nginx agrega la IP real al final de X-Forwarded-For (un solo proxy)."""
    reenviada = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if reenviada:
        return reenviada.split(',')[-1].strip()
    return request.META.get('REMOTE_ADDR', '')


class LoginAdminSeguro(AdminAuthenticationForm):
    codigo = forms.CharField(
        label='Código de verificación', required=False, max_length=20, strip=True,
        help_text='Solo si tu cuenta tiene doble factor: los 6 dígitos de la app o un código de recuperación.',
        widget=forms.TextInput(attrs={'autocomplete': 'one-time-code', 'inputmode': 'numeric'}),
    )

    error_messages = {
        **AdminAuthenticationForm.error_messages,
        'bloqueado': 'Demasiados intentos fallidos desde tu conexión. Espera 15 minutos e inténtalo de nuevo.',
        'codigo_invalido': 'El código de verificación es incorrecto o ya se usó.',
        'sin_doble_factor': 'Para entrar al admin, esta cuenta debe activar el doble factor en su perfil del sitio.',
    }

    def _clave_fallidos(self):
        return f'admin-login-fallidos:{ip_del_cliente(self.request)}' if self.request else None

    def clean(self):
        clave = self._clave_fallidos()
        if clave and cache.get(clave, 0) >= MAX_FALLIDOS:
            raise ValidationError(self.error_messages['bloqueado'], code='bloqueado')
        try:
            datos = super().clean()
            self._verificar_segundo_factor()
        except ValidationError:
            if clave:
                cache.add(clave, 0, VENTANA_BLOQUEO)
                try:
                    cache.incr(clave)
                except ValueError:  # la entrada venció entre add e incr
                    cache.set(clave, 1, VENTANA_BLOQUEO)
            raise
        if clave:
            cache.delete(clave)
        return datos

    def _verificar_segundo_factor(self):
        usuario = self.get_user()
        if usuario is None:
            return
        segundo_factor = SegundoFactor.objects.filter(usuario=usuario, activo=True).first()
        if segundo_factor is None:
            if getattr(settings, 'ADMIN_EXIGIR_2FA', False):
                self.user_cache = None
                raise ValidationError(self.error_messages['sin_doble_factor'], code='sin_doble_factor')
            return
        if not verificar_codigo(segundo_factor, self.cleaned_data.get('codigo', ''), permitir_recuperacion=True):
            self.user_cache = None
            raise ValidationError(self.error_messages['codigo_invalido'], code='codigo_invalido')
