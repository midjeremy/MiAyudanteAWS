"""Exportación anonimizada de los resultados del test (Informe 2: analítica anonimizada de tendencias).

Solo entran los resultados de cuentas con el consentimiento vigente (Ley N.° 21.719). El archivo no lleva
ningún dato que identifique a la persona:
  - sin usuario, correo, id del resultado ni respuestas individuales;
  - la fecha se generaliza al mes;
  - los porcentajes se redondean a un decimal;
  - un mes con menos de MINIMO_POR_MES resultados se omite, para que nadie pueda reconocerse en un grupo pequeño;
  - las filas se desordenan, para que el orden no permita cruzarlas con otra fuente.
"""
import csv
import random
from collections import defaultdict

from django.core.management.base import BaseCommand

from Test_Ikigai.models import Resultado
from Test_Ikigai.preguntas import AREAS, DIMENSIONES, GENERAL
from usuarios.privacidad import VERSION_POLITICA

MINIMO_POR_MES = 5
CLAVES_DIMENSION = [clave for clave, _, _ in DIMENSIONES]
CLAVES_AREA = [clave for clave, _, _ in AREAS]
CLAVES_CARRERA = [clave for clave in CLAVES_AREA if clave != GENERAL]  # 'general' no es un área de carreras
COLUMNAS = ['mes', *CLAVES_DIMENSION, *(f'area_{clave}' for clave in CLAVES_AREA), 'area_principal']


def filas_anonimas(minimo=MINIMO_POR_MES, semilla=None):
    """Devuelve (filas, meses_omitidos). Cada fila es un dict con las COLUMNAS."""
    resultados = (Resultado.objects
                  .filter(usuario__consentimientos__version_politica=VERSION_POLITICA)
                  .distinct()
                  .only('creado_en', 'puntaje_pasion', 'puntaje_vocacion', 'puntaje_profesion', 'puntaje_mision',
                        'puntajes_area'))
    por_mes = defaultdict(list)
    for r in resultados.iterator():
        areas = {clave: round(float(r.puntajes_area.get(clave, 0)), 1) for clave in CLAVES_AREA}
        fila = {
            'mes': r.creado_en.strftime('%Y-%m'),
            'pasion': round(float(r.puntaje_pasion), 1),
            'vocacion': round(float(r.puntaje_vocacion), 1),
            'profesion': round(float(r.puntaje_profesion), 1),
            'mision': round(float(r.puntaje_mision), 1),
            **{f'area_{clave}': valor for clave, valor in areas.items()},
            'area_principal': max(CLAVES_CARRERA, key=lambda clave: areas[clave]),
        }
        por_mes[fila['mes']].append(fila)

    filas, omitidos = [], {}
    for mes, grupo in sorted(por_mes.items()):
        if len(grupo) < minimo:
            omitidos[mes] = len(grupo)
        else:
            filas.extend(grupo)
    random.Random(semilla).shuffle(filas)
    return filas, omitidos


class Command(BaseCommand):
    help = 'Exporta en CSV los resultados del test Ikigai anonimizados (solo cuentas con consentimiento vigente)'

    def add_arguments(self, parser):
        parser.add_argument('--salida', help='Archivo CSV de salida (por defecto, la salida estándar)')
        parser.add_argument('--minimo', type=int, default=MINIMO_POR_MES,
                            help=f'Resultados mínimos por mes para incluirlo (por defecto {MINIMO_POR_MES})')

    @staticmethod
    def escribir(destino, filas):
        escritor = csv.DictWriter(destino, fieldnames=COLUMNAS, lineterminator='\n')
        escritor.writeheader()
        escritor.writerows(filas)

    def handle(self, *args, **opciones):
        filas, omitidos = filas_anonimas(max(1, opciones['minimo']))
        if opciones['salida']:
            with open(opciones['salida'], 'w', newline='', encoding='utf-8') as archivo:
                self.escribir(archivo, filas)
        else:
            self.escribir(self.stdout, filas)
        for mes, cantidad in omitidos.items():
            self.stderr.write(f'Mes {mes} omitido: {cantidad} resultado(s), menos que el mínimo de {opciones["minimo"]}.')
        self.stderr.write(f'{len(filas)} resultado(s) exportado(s).')
