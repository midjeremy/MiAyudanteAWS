import re
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import CodigoRecuperacion
from .views import MAX_CODIGOS_POR_HORA, MAX_INTENTOS_CODIGO

User = get_user_model()

SOLICITAR = '/api/v1/auth/password-reset/'
VERIFICAR = '/api/v1/auth/password-reset/verify/'
CONFIRMAR = '/api/v1/auth/password-reset/confirm/'
CLAVE_NUEVA = 'Orientacion-2026!'


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RecuperacionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='estudiante@example.com', email='estudiante@example.com', password='Clave-anterior-1',
            first_name='Ana',
        )

    def pedir_codigo(self, correo='estudiante@example.com'):
        respuesta = self.client.post(SOLICITAR, {'correo': correo}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        return re.search(r'\b(\d{6})\b', mail.outbox[-1].body).group(1) if mail.outbox else None

    def otro_codigo(self, codigo):
        return f'{(int(codigo) + 1) % 1_000_000:06d}'

    # Punto 1: la app está instalada y la tabla existe
    def test_flujo_completo_cambia_la_contrasena(self):
        codigo = self.pedir_codigo()
        self.assertEqual(self.client.post(VERIFICAR, {'correo': 'estudiante@example.com', 'codigo': codigo},
                                          format='json').status_code, 200)
        respuesta = self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com', 'codigo': codigo,
                                                 'password': CLAVE_NUEVA}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(CLAVE_NUEVA))
        # El código ya no sirve una segunda vez
        cache.clear()
        respuesta = self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com', 'codigo': codigo,
                                                 'password': 'Otra-clave-2026!'}, format='json')
        self.assertEqual(respuesta.status_code, 400)

    # Punto 2: confirmar también cuenta intentos
    def test_confirmar_cuenta_intentos_y_bloquea_el_codigo(self):
        codigo = self.pedir_codigo()
        for _ in range(MAX_INTENTOS_CODIGO):
            cache.clear()  # aquí se prueba el límite por código, no el límite por IP
            respuesta = self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com',
                                                     'codigo': self.otro_codigo(codigo), 'password': CLAVE_NUEVA},
                                         format='json')
            self.assertEqual(respuesta.status_code, 400)
        cache.clear()
        # Con los intentos agotados, ni el código correcto sirve
        respuesta = self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com', 'codigo': codigo,
                                                 'password': CLAVE_NUEVA}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.check_password(CLAVE_NUEVA))

    def test_contrasena_debil_no_gasta_el_codigo(self):
        codigo = self.pedir_codigo()
        respuesta = self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com', 'codigo': codigo,
                                                 'password': '123'}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        respuesta = self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com', 'codigo': codigo,
                                                 'password': CLAVE_NUEVA}, format='json')
        self.assertEqual(respuesta.status_code, 200)

    def test_codigo_vencido_no_sirve(self):
        codigo = self.pedir_codigo()
        CodigoRecuperacion.objects.update(creado_en=timezone.now() - timedelta(minutes=11))
        respuesta = self.client.post(VERIFICAR, {'correo': 'estudiante@example.com', 'codigo': codigo},
                                     format='json')
        self.assertEqual(respuesta.status_code, 400)

    # Punto 3: límites por IP y por cuenta
    def test_limite_por_ip_al_verificar(self):
        self.pedir_codigo()
        codigos = [self.client.post(VERIFICAR, {'correo': 'estudiante@example.com', 'codigo': '000000'},
                                    format='json').status_code for _ in range(6)]
        self.assertEqual(codigos[-1], 429)

    def test_limite_por_ip_al_solicitar(self):
        codigos = [self.client.post(SOLICITAR, {'correo': f'nadie{i}@example.com'}, format='json').status_code
                   for i in range(4)]
        self.assertEqual(codigos, [200, 200, 200, 429])

    def test_un_codigo_por_minuto_por_cuenta(self):
        self.pedir_codigo()
        cache.clear()  # otra IP
        self.pedir_codigo()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(CodigoRecuperacion.objects.count(), 1)

    def test_maximo_de_codigos_por_hora(self):
        for _ in range(MAX_CODIGOS_POR_HORA + 2):
            cache.clear()
            CodigoRecuperacion.objects.update(creado_en=timezone.now() - timedelta(minutes=2))
            self.pedir_codigo()
        self.assertEqual(len(mail.outbox), MAX_CODIGOS_POR_HORA)

    # Punto 4: no revela qué correos tienen cuenta
    def test_misma_respuesta_exista_o_no_la_cuenta(self):
        existe = self.client.post(SOLICITAR, {'correo': 'estudiante@example.com'}, format='json')
        no_existe = self.client.post(SOLICITAR, {'correo': 'nadie@example.com'}, format='json')
        self.assertEqual((existe.status_code, existe.json()), (no_existe.status_code, no_existe.json()))
        verif_existe = self.client.post(VERIFICAR, {'correo': 'estudiante@example.com', 'codigo': '000001'},
                                        format='json')
        verif_no_existe = self.client.post(VERIFICAR, {'correo': 'nadie@example.com', 'codigo': '000001'},
                                           format='json')
        self.assertEqual(verif_existe.json(), verif_no_existe.json())

    def test_fallo_del_correo_no_da_error_500(self):
        with mock.patch('Recuperacion_email.views.send_mail', side_effect=OSError('SMTP caído')):
            respuesta = self.client.post(SOLICITAR, {'correo': 'estudiante@example.com'}, format='json')
        self.assertEqual(respuesta.status_code, 200)

    # Punto 5: cierra las sesiones abiertas y avisa
    def test_cambio_cierra_las_sesiones_abiertas(self):
        refresco = RefreshToken.for_user(self.user)
        acceso = str(refresco.access_token)
        self.assertEqual(self.client.get('/api/v1/auth/perfil/', HTTP_AUTHORIZATION=f'Bearer {acceso}').status_code,
                         200)
        codigo = self.pedir_codigo()
        self.client.post(CONFIRMAR, {'correo': 'estudiante@example.com', 'codigo': codigo, 'password': CLAVE_NUEVA},
                         format='json')
        self.assertEqual(self.client.get('/api/v1/auth/perfil/', HTTP_AUTHORIZATION=f'Bearer {acceso}').status_code,
                         401)
        self.assertEqual(self.client.post('/api/v1/auth/refresh/', {'refresh': str(refresco)}, format='json')
                         .status_code, 401)
        self.assertIn('cambiada', mail.outbox[-1].subject)
