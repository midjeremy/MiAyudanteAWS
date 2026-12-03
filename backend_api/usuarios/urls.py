from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    ActivarDobleFactorView, ConfirmarDobleFactorView, ConsentimientoView, CuentaView, DesactivarDobleFactorView,
    FavoritosView, FavoritoView, LoginView, LogoutView, MisDatosView, PerfilView, RegistroView, ResultadoTestView,
    VerificarDobleFactorView,
)

urlpatterns = [
    path('api/v1/auth/registro/', RegistroView.as_view(), name='auth_registro'),
    path('api/v1/auth/login/', LoginView.as_view(), name='auth_login'),
    path('api/v1/auth/logout/', LogoutView.as_view(), name='auth_logout'),
    # Renueva el token de acceso con el de refresco (un token revocado al cerrar sesión ya no sirve)
    path('api/v1/auth/refresh/', TokenRefreshView.as_view(), name='auth_refresh'),
    path('api/v1/auth/perfil/', PerfilView.as_view(), name='auth_perfil'),
    # Doble factor con app autenticadora (TOTP)
    path('api/v1/auth/2fa/verificar/', VerificarDobleFactorView.as_view(), name='auth_2fa_verificar'),
    path('api/v1/auth/2fa/activar/', ActivarDobleFactorView.as_view(), name='auth_2fa_activar'),
    path('api/v1/auth/2fa/confirmar/', ConfirmarDobleFactorView.as_view(), name='auth_2fa_confirmar'),
    path('api/v1/auth/2fa/desactivar/', DesactivarDobleFactorView.as_view(), name='auth_2fa_desactivar'),
    # Ley N.° 21.719: consentimiento y derechos del titular
    path('api/v1/auth/consentimiento/', ConsentimientoView.as_view(), name='auth_consentimiento'),
    path('api/v1/auth/mis-datos/', MisDatosView.as_view(), name='auth_mis_datos'),
    path('api/v1/auth/mis-datos/resultados/<int:pk>/', ResultadoTestView.as_view(), name='auth_borrar_resultado'),
    # Carreras guardadas en la cuenta
    path('api/v1/auth/favoritos/', FavoritosView.as_view(), name='auth_favoritos'),
    path('api/v1/auth/favoritos/<int:oferta_id>/', FavoritoView.as_view(), name='auth_favorito'),
    path('api/v1/auth/cuenta/', CuentaView.as_view(), name='auth_cuenta'),
]
