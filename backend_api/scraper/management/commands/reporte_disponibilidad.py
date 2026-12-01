"""KPI-05: disponibilidad medida solo dentro de las ventanas de operación comprometidas.

En AWS Academy Learner Lab la EC2 está encendida solo durante las sesiones, así que el denominador no puede ser
las horas totales del mes. Aquí:
  ventana     = minutos en que la EC2 estuvo encendida (minutos con datos de CPUUtilization de AWS/EC2, que solo
                existen con la instancia en marcha; la métrica básica llega cada 5 minutos)
  disponible  = minutos de la ventana con HealthDeep = 1 (monitor de /health/deep, cada minuto)
  KPI-05 (%)  = disponible ÷ ventana × 100
Dentro de la ventana, un minuto sin dato de HealthDeep cuenta como no disponible (el monitor no pudo comprobarlo).
"""
from datetime import date, datetime, time, timedelta, timezone as tz

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

META = 99.5
PERIODO_EC2 = 300


def _datos(cw, espacio, metrica, dimensiones, inicio, fin, periodo, estadistica):
    """get_metric_statistics no pagina (máximo 1.440 puntos): se llama por tramos de un día."""
    return cw.get_metric_statistics(Namespace=espacio, MetricName=metrica, Dimensions=dimensiones, StartTime=inicio,
                                    EndTime=fin, Period=periodo, Statistics=[estadistica])['Datapoints']


def minutos_de_ventana(cw, instancia, inicio, fin):
    minutos = set()
    dia = inicio
    while dia < fin:
        hasta = min(dia + timedelta(days=1), fin)
        for p in _datos(cw, 'AWS/EC2', 'CPUUtilization', [{'Name': 'InstanceId', 'Value': instancia}],
                        dia, hasta, PERIODO_EC2, 'SampleCount'):
            base = p['Timestamp'].replace(second=0, microsecond=0)
            minutos.update(base + timedelta(minutes=m) for m in range(PERIODO_EC2 // 60))
        dia = hasta
    return minutos


def minutos_disponibles(cw, inicio, fin):
    minutos = set()
    dia = inicio
    while dia < fin:
        hasta = min(dia + timedelta(days=1), fin)
        for p in _datos(cw, 'MiAyudante', 'HealthDeep', [], dia, hasta, 60, 'Minimum'):
            if p['Minimum'] >= 1:
                minutos.add(p['Timestamp'].replace(second=0, microsecond=0))
        dia = hasta
    return minutos


def calcular(cw, instancia, inicio, fin):
    ventana = minutos_de_ventana(cw, instancia, inicio, fin)
    disponibles = minutos_disponibles(cw, inicio, fin) & ventana
    tasa = round(len(disponibles) / len(ventana) * 100, 2) if ventana else None
    return {'ventana': len(ventana), 'disponibles': len(disponibles),
            'no_disponibles': len(ventana) - len(disponibles), 'tasa': tasa}


class Command(BaseCommand):
    help = 'KPI-05: disponibilidad dentro de las ventanas en que la EC2 estuvo encendida (por defecto, el mes en curso)'

    def add_arguments(self, parser):
        parser.add_argument('--instancia', required=True, help='Id de la EC2 (i-...), la que ejecuta el monitor')
        parser.add_argument('--desde', type=date.fromisoformat, help='AAAA-MM-DD (por defecto, día 1 del mes)')
        parser.add_argument('--hasta', type=date.fromisoformat, help='AAAA-MM-DD, incluido (por defecto, hoy)')

    def handle(self, *args, **opciones):
        hoy = datetime.now(tz.utc).date()
        desde = opciones['desde'] or hoy.replace(day=1)
        hasta = opciones['hasta'] or hoy
        inicio = datetime.combine(desde, time.min, tzinfo=tz.utc)
        fin = datetime.combine(hasta + timedelta(days=1), time.min, tzinfo=tz.utc)
        try:
            cw = boto3.client('cloudwatch', region_name=getattr(settings, 'AWS_S3_REGION_NAME', None) or 'us-east-1')
            r = calcular(cw, opciones['instancia'], inicio, fin)
        except (BotoCoreError, ClientError) as error:
            raise CommandError(f'No se pudieron leer las métricas de CloudWatch: {error}') from error
        self.stdout.write(f'KPI-05 del {desde} al {hasta} (UTC), meta {META} % dentro de la ventana de operación')
        self.stdout.write(f'  Ventana (EC2 encendida): {r["ventana"]} min ({r["ventana"] / 60:.1f} h)')
        self.stdout.write(f'  Disponible (/health/deep OK): {r["disponibles"]} min')
        self.stdout.write(f'  No disponible o sin medición: {r["no_disponibles"]} min')
        if r['tasa'] is None:
            self.stdout.write('  Disponibilidad: sin ventana de operación en el período')
        else:
            estado = 'cumple' if r['tasa'] >= META else 'no cumple'
            self.stdout.write(f'  Disponibilidad: {r["tasa"]} % ({estado})')
