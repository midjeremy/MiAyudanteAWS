from datetime import timedelta
from django.conf import settings
from django.db import models
from django.utils import timezone

# Create your models here.
#Modelo del codigo de recuperación de contraseña
class CodigoRecuperacion(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='codigos_recuperacion',
    )
    codigo_hash = models.CharField(max_length=128)
    creado_en = models.DateTimeField(auto_now_add=True)
    intentos = models.PositiveSmallIntegerField(default=0)
    usado = models.BooleanField(default=False)

    def esta_expirado(self, minutos: int = 10) -> bool:
        return timezone.now() > (self.creado_en + timedelta(minutes=minutos))

    def __str__(self) -> str:
        return f"Código para {self.user.email} ({'usado' if self.usado else 'activo'})"