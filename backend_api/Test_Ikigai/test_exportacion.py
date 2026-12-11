"""Exportación anonimizada de resultados del test: sin datos personales y solo con consentimiento vigente."""
import csv
import io
import os
import tempfile
from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from usuarios.models import Consentimiento
from usuarios.privacidad import VERSION_POLITICA

from .management.commands.exportar_resultados_anonimos import COLUMNAS
from .models import Resultado

AREAS = {'tecnologia': 90.0, 'salud': 40.0, 'economia': 55.55, 'industria': 10, 'arte': 20, 'educacion': 30,
         'naturaleza': 5, 'turismo': 0, 'general': 99}


class ExportacionAnonimaTests(TestCase):
    def crear(self, n, mes=11, consentimiento=True, version=VERSION_POLITICA):
        Usuario = get_user_model()
        for i in range(n):
            correo = f'persona{mes}-{version}-{consentimiento}-{i}@correo.cl'
            usuario = Usuario.objects.create_user(username=correo, email=correo, password='Clave-Segura-2026')
            if consentimiento:
                Consentimiento.objects.create(usuario=usuario, version_politica=version, declara_edad_minima=True)
            r = Resultado.objects.create(usuario=usuario, puntaje_pasion=Decimal('75.25'), puntaje_vocacion=60,
                                         puntaje_profesion=50, puntaje_mision=40, puntajes_area=AREAS,
                                         respuestas={'1': 5})
            Resultado.objects.filter(pk=r.pk).update(
                creado_en=timezone.make_aware(datetime(2026, mes, 3 + i, 15, 30)))

    def exportar(self, *args):
        salida, avisos = io.StringIO(), io.StringIO()
        call_command('exportar_resultados_anonimos', *args, stdout=salida, stderr=avisos)
        return list(csv.DictReader(io.StringIO(salida.getvalue()))), avisos.getvalue()

    def test_sin_datos_personales_y_con_fecha_generalizada(self):
        self.crear(5)
        filas, avisos = self.exportar()
        self.assertEqual(len(filas), 5)
        self.assertEqual(list(filas[0]), COLUMNAS)
        fila = filas[0]
        self.assertEqual(fila['mes'], '2026-11')
        self.assertEqual(fila['pasion'], '75.2')
        self.assertEqual(fila['area_economia'], '55.5')
        self.assertEqual(fila['area_principal'], 'tecnologia')
        texto = ','.join(fila.values())
        self.assertNotIn('@', texto)
        self.assertIn('5 resultado(s) exportado(s)', avisos)

    def test_solo_cuentas_con_consentimiento_vigente(self):
        self.crear(5)
        self.crear(3, consentimiento=False)
        self.crear(3, version='2020-01')
        filas, _ = self.exportar()
        self.assertEqual(len(filas), 5)

    def test_omite_los_meses_con_pocos_resultados(self):
        self.crear(5, mes=11)
        self.crear(2, mes=12)
        filas, avisos = self.exportar()
        self.assertEqual({f['mes'] for f in filas}, {'2026-11'})
        self.assertIn('Mes 2026-12 omitido: 2', avisos)

    def test_minimo_configurable_y_archivo(self):
        self.crear(2, mes=12)
        ruta = os.path.join(tempfile.mkdtemp(), 'resultados.csv')
        call_command('exportar_resultados_anonimos', '--minimo', '2', '--salida', ruta,
                     stdout=io.StringIO(), stderr=io.StringIO())
        with open(ruta, encoding='utf-8') as archivo:
            self.assertEqual(len(list(csv.DictReader(archivo))), 2)
