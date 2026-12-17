"""KPI-01 / CP-12 (ID 54): cobertura del lote contra el inventario de referencia (N_ref) del portal."""
from io import StringIO
from types import SimpleNamespace

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from scraper.duoc.spider import DuocSpider
from scraper.etl import normalizar_url, registrar_cobertura
from scraper.models import Institucion, LoteScrapingS3

INVENTARIO = [f'https://www.duoc.cl/carreras/carrera-{i}/' for i in range(1, 21)]


class RegistrarCoberturaTests(SimpleTestCase):
    def test_calcula_cobertura_y_faltantes(self):
        lote = SimpleNamespace()
        # Las cargadas pueden venir con otra forma de URL (http, sin barra final, mayúsculas)
        cargadas = [url.replace('https://', 'http://').rstrip('/').upper() for url in INVENTARIO[:19]]
        faltantes = registrar_cobertura(lote, INVENTARIO, cargadas, 'Sitemap de prueba')
        self.assertEqual((lote.n_ref, lote.carreras_cargadas, lote.cobertura), (20, 19, 95.0))
        self.assertEqual(faltantes, [INVENTARIO[19]])
        self.assertEqual(lote.faltantes, INVENTARIO[19])
        self.assertEqual(lote.fuente_n_ref, 'Sitemap de prueba')

    def test_cargadas_fuera_del_inventario_no_suben_la_cobertura(self):
        lote = SimpleNamespace()
        registrar_cobertura(lote, INVENTARIO[:2], [INVENTARIO[0], 'https://www.duoc.cl/carreras/otra/'], 'x')
        self.assertEqual((lote.n_ref, lote.carreras_cargadas, lote.cobertura), (2, 1, 50.0))

    def test_inventario_vacio(self):
        lote = SimpleNamespace()
        registrar_cobertura(lote, [], [], 'x')
        self.assertEqual((lote.n_ref, lote.cobertura), (0, None))

    def test_normalizar_url(self):
        self.assertEqual(normalizar_url('HTTPS://www.Duoc.cl/carreras/a/'), normalizar_url('http://www.duoc.cl/carreras/a'))


class InventarioSitemapTests(SimpleTestCase):
    def test_guarda_solo_las_carreras_del_sitemap(self):
        spider = DuocSpider()
        entradas = [{'loc': 'https://www.duoc.cl/carreras/diseno-grafico/'}, {'loc': 'https://www.duoc.cl/sedes/maipu/'}]
        self.assertEqual(list(spider.sitemap_filter(entradas)), entradas)  # no descarta nada del rastreo
        self.assertEqual(spider.inventario, {'https://www.duoc.cl/carreras/diseno-grafico/'})


class ReporteKpi01Tests(TestCase):
    def reporte(self, *args):
        salida = StringIO()
        call_command('reporte_kpi01', *args, stdout=salida, no_color=True)
        return salida.getvalue()

    def test_reporta_el_ultimo_lote_completo_de_cada_institucion(self):
        duoc = Institucion.objects.create(codigo='DUOC', nombre='Duoc UC')
        inacap = Institucion.objects.create(codigo='INACAP', nombre='INACAP')
        lote = LoteScrapingS3.objects.create(institucion=duoc, estado_etl='COMPLETADO', total_ofertas=566)
        registrar_cobertura(lote, INVENTARIO, INVENTARIO[:19], 'Sitemap de carreras de duoc.cl')
        lote.save()
        LoteScrapingS3.objects.create(institucion=duoc, estado_etl='PARCIAL')  # parcial (sin N_ref): no cuenta
        otro = LoteScrapingS3.objects.create(institucion=inacap, estado_etl='PARCIAL')
        registrar_cobertura(otro, INVENTARIO[:10], INVENTARIO[:9], 'Índice de INACAP')
        otro.save()

        texto = self.reporte('--faltantes')
        self.assertIn(f'Duoc UC: lote {lote.id}', texto)
        self.assertIn('N_ref: 20 (Sitemap de carreras de duoc.cl)', texto)
        self.assertIn('Cobertura: 95.00 % → CUMPLE', texto)
        self.assertIn(f'- {INVENTARIO[19]}', texto)
        self.assertIn('Cobertura: 90.00 % → NO CUMPLE', texto)

    def test_sin_lotes(self):
        self.assertIn('Todavía no hay lotes completos', self.reporte())
