"""Casos de prueba que no se ejecutan desde el navegador (ver scripts/e2e/README.md).

CP-11: un lote con la estructura HTML alterada queda en ERROR con el motivo y no toca el catálogo vigente.
CP-14 (parte de privacidad): una consulta al asistente con un correo en el texto no queda guardada en la base.
"""
from unittest import mock

from django.apps import apps
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient
from scrapy.http import HtmlResponse, Request

from scraper.duoc.spider import DuocSpider
from scraper.management.commands import run_duoc_scraper
from scraper.models import Carrera, Institucion, Jornada, LoteScrapingS3, OfertaAcademica, Sede

# Página de carrera con otra estructura: sin <h1> ni tarjetas de sede (como si Duoc UC cambiara su plantilla)
HTML_ALTERADO = b"""<html><body><div class="nuevo-diseno"><span class="titulo">Diseno Grafico</span>
<div class="precios">Arancel: $300.000</div></div></body></html>"""


def items_con_html_alterado(cantidad=40):
    spider = DuocSpider()
    items = []
    for i in range(cantidad):
        url = f'https://www.duoc.cl/carreras/carrera-{i}/'
        respuesta = HtmlResponse(url=url, body=HTML_ALTERADO, encoding='utf-8', request=Request(url))
        items += [item for item in spider.parse_carrera(respuesta) if isinstance(item, dict)]
    return items


class Cp11CargaFallidaTests(TestCase):
    def setUp(self):
        self.duoc = Institucion.objects.create(codigo='DUOC', nombre='Duoc UC')
        carrera = Carrera.objects.create(nombre_carrera='Diseño Gráfico', institucion=self.duoc)
        sede = Sede.objects.create(nombre_sede='Maipú', institucion=self.duoc)
        jornada = Jornada.objects.create(tipo_jornada='Diurna', modalidad='Presencial')
        self.vigente = OfertaAcademica.objects.create(
            institucion=self.duoc, carrera=carrera, sede=sede, jornada=jornada, arancel_anual_clp=3864000)
        patcher = mock.patch.object(run_duoc_scraper.Command, 'respaldar_en_s3', return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_lote_con_html_alterado_queda_en_error_y_no_toca_el_catalogo(self):
        items = items_con_html_alterado()
        self.assertTrue(items)
        self.assertTrue(all(not item['nombre'] and not item['ofertas'] for item in items))

        with mock.patch.object(run_duoc_scraper.Command, 'extraer', return_value=items):
            with self.assertRaisesMessage(CommandError, 'posible cambio en el sitio'):
                call_command('run_duoc_scraper', stdout=mock.Mock())

        lote = LoteScrapingS3.objects.get()
        self.assertEqual(lote.estado_etl, 'ERROR')
        self.assertEqual(lote.errores, len(items))
        self.assertIn('Sin nombre: https://www.duoc.cl/carreras/carrera-0/', lote.detalle_errores)
        # El catálogo vigente sigue igual: la oferta existe, con su arancel y sin cambiar de lote
        self.vigente.refresh_from_db()
        self.assertEqual(self.vigente.arancel_anual_clp, 3864000)
        self.assertEqual(OfertaAcademica.objects.count(), 1)


class Cp14PrivacidadAsistenteTests(TestCase):
    def filas_por_tabla(self):
        return {modelo._meta.db_table: modelo.objects.count() for modelo in apps.get_models()}

    def test_consulta_con_correo_no_queda_guardada(self):
        cache.clear()
        antes = self.filas_por_tabla()
        mensaje = 'Soy ana.perez@ejemplo.cl, ¿qué carreras de diseño hay?'
        with mock.patch('chatbot.views.generar_respuesta_rag', return_value='Diseño Gráfico en Duoc UC.') as rag:
            respuesta = APIClient().post('/api/chatbot/', {'mensaje': mensaje}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        rag.assert_called_once()
        cache.clear()  # el límite de mensajes por IP usa la caché en la base: no es parte de la conversación
        self.assertEqual(self.filas_por_tabla(), antes)
