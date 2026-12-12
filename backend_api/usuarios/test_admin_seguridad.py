"""Login del admin de Django: doble factor, ADMIN_EXIGIR_2FA y bloqueo tras intentos fallidos."""
from unittest import mock

import pyotp
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings

from . import admin_seguridad
from .doble_factor import hash_codigo
from .models import SegundoFactor

LOGIN = '/admin/login/?next=/admin/'
CORREO = 'admin@correo.cl'
CLAVE = 'Clave-Admin-2026'


class LoginAdminTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = get_user_model().objects.create_user(username=CORREO, email=CORREO, password=CLAVE,
                                                          is_staff=True, is_superuser=True)

    def entrar(self, clave=CLAVE, codigo='', ip='203.0.113.7'):
        return self.client.post(LOGIN, {'username': CORREO, 'password': clave, 'codigo': codigo,
                                        'next': '/admin/'}, REMOTE_ADDR=ip)

    def activar_doble_factor(self):
        secreto = pyotp.random_base32()
        SegundoFactor.objects.create(usuario=self.admin, secreto=secreto, activo=True,
                                     codigos_recuperacion=[hash_codigo('ABCD-EFGH')])
        return secreto

    def assert_dentro(self, respuesta):
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(respuesta['Location'], '/admin/')

    def test_formulario_muestra_el_campo_del_codigo(self):
        respuesta = self.client.get(LOGIN)
        self.assertContains(respuesta, 'name="codigo"')
        self.assertContains(respuesta, 'Código de verificación')

    def test_sin_doble_factor_entra_con_la_contrasena(self):
        self.assert_dentro(self.entrar())

    def test_con_doble_factor_exige_el_codigo(self):
        self.activar_doble_factor()
        respuesta = self.entrar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'incorrecto o ya se usó')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_con_doble_factor_entra_con_un_codigo_valido(self):
        secreto = self.activar_doble_factor()
        self.assert_dentro(self.entrar(codigo=pyotp.TOTP(secreto).now()))

    def test_el_mismo_codigo_no_sirve_dos_veces(self):
        secreto = self.activar_doble_factor()
        codigo = pyotp.TOTP(secreto).now()
        self.assert_dentro(self.entrar(codigo=codigo))
        self.client.logout()
        self.assertEqual(self.entrar(codigo=codigo).status_code, 200)

    def test_acepta_un_codigo_de_recuperacion(self):
        self.activar_doble_factor()
        self.assert_dentro(self.entrar(codigo='ABCD-EFGH'))

    @override_settings(ADMIN_EXIGIR_2FA=True)
    def test_exigir_doble_factor_bloquea_a_staff_sin_el(self):
        respuesta = self.entrar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'debe activar el doble factor')
        self.assertNotIn('_auth_user_id', self.client.session)

    @override_settings(ADMIN_EXIGIR_2FA=True)
    def test_exigir_doble_factor_deja_entrar_a_quien_lo_tiene(self):
        secreto = self.activar_doble_factor()
        self.assert_dentro(self.entrar(codigo=pyotp.TOTP(secreto).now()))

    def test_bloquea_la_ip_tras_varios_intentos_fallidos(self):
        for _ in range(admin_seguridad.MAX_FALLIDOS):
            self.assertEqual(self.entrar(clave='otra-clave').status_code, 200)
        respuesta = self.entrar()  # contraseña correcta, pero la IP quedó bloqueada
        self.assertContains(respuesta, 'Demasiados intentos fallidos')
        self.assertNotIn('_auth_user_id', self.client.session)
        # Otra IP no queda bloqueada
        self.assert_dentro(self.entrar(ip='198.51.100.20'))

    def test_un_login_correcto_reinicia_el_contador(self):
        for _ in range(admin_seguridad.MAX_FALLIDOS - 1):
            self.entrar(clave='otra-clave')
        self.assert_dentro(self.entrar())
        self.client.logout()
        for _ in range(admin_seguridad.MAX_FALLIDOS - 1):
            self.entrar(clave='otra-clave')
        self.assert_dentro(self.entrar())

    def test_usa_la_ip_que_agrega_nginx(self):
        peticion = mock.Mock(META={'HTTP_X_FORWARDED_FOR': '1.1.1.1, 203.0.113.9', 'REMOTE_ADDR': '127.0.0.1'})
        self.assertEqual(admin_seguridad.ip_del_cliente(peticion), '203.0.113.9')
