"""KPI-04: intentos del test con la misma población en iniciados y terminados (con y sin sesión)."""
import uuid
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from Test_Ikigai.management.commands.reporte_kpi04 import calcular
from Test_Ikigai.models import IntentoTest, Pregunta

INTENTOS = '/api/v1/ikigai/intentos/'
RESULTADO = '/api/v1/ikigai/resultado/'


class IntentosTests(TestCase):
    def setUp(self):
        cache.clear()
        self.cliente = APIClient()
        self.respuestas = {str(p.numero): 4 for p in Pregunta.objects.all()}
        self.assertEqual(len(self.respuestas), 40)  # banco cargado por la migración 0002

    def iniciar(self, cliente=None):
        respuesta = (cliente or self.cliente).post(INTENTOS, format='json')
        self.assertEqual(respuesta.status_code, 201)
        return respuesta.data['intento']

    def test_sin_sesion_se_inicia_y_se_termina(self):
        intento = self.iniciar()
        self.assertFalse(IntentoTest.objects.get(pk=intento).con_sesion)
        r = self.cliente.post(RESULTADO, {'respuestas': self.respuestas, 'intento': intento}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(IntentoTest.objects.get(pk=intento).terminado_en)

    def test_con_sesion_queda_marcado(self):
        usuario = get_user_model().objects.create_user('ana@correo.cl', 'ana@correo.cl', 'Clave-Segura-2026')
        cliente = APIClient()
        cliente.force_authenticate(usuario)
        intento = self.iniciar(cliente)
        self.assertTrue(IntentoTest.objects.get(pk=intento).con_sesion)
        cliente.post(RESULTADO, {'respuestas': self.respuestas, 'intento': intento}, format='json')
        self.assertIsNotNone(IntentoTest.objects.get(pk=intento).terminado_en)

    def test_intento_invalido_o_repetido_no_rompe_el_calculo(self):
        for valor in ('basura', str(uuid.uuid4()), None, 123):
            r = self.cliente.post(RESULTADO, {'respuestas': self.respuestas, 'intento': valor}, format='json')
            self.assertEqual(r.status_code, 200, valor)
        intento = self.iniciar()
        self.cliente.post(RESULTADO, {'respuestas': self.respuestas, 'intento': intento}, format='json')
        primera = IntentoTest.objects.get(pk=intento).terminado_en
        self.cliente.post(RESULTADO, {'respuestas': self.respuestas, 'intento': intento}, format='json')
        self.assertEqual(IntentoTest.objects.get(pk=intento).terminado_en, primera)

    def test_respuestas_incompletas_no_terminan_el_intento(self):
        intento = self.iniciar()
        r = self.cliente.post(RESULTADO, {'respuestas': {'1': 4}, 'intento': intento}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIsNone(IntentoTest.objects.get(pk=intento).terminado_en)

    def test_reporte_kpi04(self):
        ahora = timezone.now()
        for terminado, sesion in ((True, False), (True, True), (False, False), (True, False), (False, True)):
            IntentoTest.objects.create(con_sesion=sesion, terminado_en=ahora if terminado else None)
        viejo = IntentoTest.objects.create()
        IntentoTest.objects.filter(pk=viejo.pk).update(iniciado_en=ahora - timedelta(days=400))
        hoy = timezone.localdate()
        r = calcular(hoy, hoy)
        self.assertEqual((r['iniciados'], r['terminados'], r['tasa']), (5, 3, 60.0))
        self.assertEqual((r['iniciados_con_sesion'], r['terminados_con_sesion']), (2, 1))
        salida = StringIO()
        call_command('reporte_kpi04', stdout=salida)
        self.assertIn('60.0 % (no cumple)', salida.getvalue())
