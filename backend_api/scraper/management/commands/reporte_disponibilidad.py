"""KPI-05: disponibilidad medida solo dentro de las ventanas de operación comprometidas.

En AWS Academy Learner Lab la EC2 está encendida solo durante las sesiones, así que el denominador no puede ser
las horas totales del mes. Aquí:
  ventana     = minutos en que la EC2 estuvo encendida (minutos con datos de CPUUtilization de AWS/EC2, que solo
                existen con la instancia en marcha; la métrica básica llega cada 5 minutos)
  disponible  = minutos de la ventana con HealthDeep = 1 (monitor de /health/deep, cada minuto)
  KPI-05 (%)  = disponible ÷ ventana × 100
Dentro de la ventana, un minuto sin dato de HealthDeep cuenta como no disponible (el monitor no pudo comprobarlo).

Bordes de sesión: la ventana se arma con puntos de 5 minutos y el monitor corre en la misma EC2 (cron cada minuto),
así que al encender el laboratorio pasan unos minutos sin dato mientras arranca el sistema, y al apagarlo el último
punto de 5 minutos cubre minutos en que la EC2 ya se estaba deteniendo. Esos minutos sin dato, solo en los primeros
BORDE_INICIO y en los últimos BORDE_FIN minutos de cada sesión, son arranque o apagado del laboratorio (exclusión
del SLA 01: tiempo con el laboratorio apagado) y se descuentan de la ventana. No se descuentan:
  - los minutos con HealthDeep = 0 (caída real), estén donde estén;
  - los minutos sin dato en medio de una sesión.
El reporte muestra las dos cifras: la bruta y la que descuenta los bordes.
"""
from datetime import date, datetime, time, timedelta, timezone as tz

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

META = 99.5
PERIODO_EC2 = 300
BORDE_INICIO = 10
BORDE_FIN = 5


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


def minutos_del_monitor(cw, inicio, fin):
    """Devuelve (minutos con HealthDeep = 1, minutos con HealthDeep = 0)."""
    ok, caidos = set(), set()
    dia = inicio
    while dia < fin:
        hasta = min(dia + timedelta(days=1), fin)
        for p in _datos(cw, 'MiAyudante', 'HealthDeep', [], dia, hasta, 60, 'Minimum'):
            minuto = p['Timestamp'].replace(second=0, microsecond=0)
            (ok if p['Minimum'] >= 1 else caidos).add(minuto)
        dia = hasta
    return ok, caidos


def minutos_disponibles(cw, inicio, fin):
    return minutos_del_monitor(cw, inicio, fin)[0]


def sesiones(ventana):
    """Agrupa los minutos de la ventana en sesiones continuas (cada encendido del laboratorio)."""
    grupos = []
    for minuto in sorted(ventana):
        if grupos and minuto - grupos[-1][-1] == timedelta(minutes=1):
            grupos[-1].append(minuto)
        else:
            grupos.append([minuto])
    return grupos


def tramos(minutos):
    """[(desde, hasta, minutos)] para listar los minutos no disponibles."""
    return [(g[0], g[-1], len(g)) for g in sesiones(minutos)]


def calcular(cw, instancia, inicio, fin):
    ventana = minutos_de_ventana(cw, instancia, inicio, fin)
    ok, caidos = minutos_del_monitor(cw, inicio, fin)
    disponibles = ok & ventana
    caidas = caidos & ventana
    sin_dato = ventana - ok - caidos

    borde = set()
    for sesion in sesiones(ventana):
        extremos = set(sesion[:BORDE_INICIO]) | set(sesion[-BORDE_FIN:])
        borde |= extremos & sin_dato
    ventana_efectiva = len(ventana) - len(borde)

    def tasa(total):
        return round(len(disponibles) / total * 100, 2) if total else None

    return {'ventana': len(ventana), 'disponibles': len(disponibles),
            'no_disponibles': len(ventana) - len(disponibles), 'tasa': tasa(len(ventana)),
            'sesiones': len(sesiones(ventana)), 'caidas': len(caidas), 'sin_dato_borde': len(borde),
            'sin_dato_interior': len(sin_dato - borde), 'ventana_efectiva': ventana_efectiva,
            'tasa_efectiva': tasa(ventana_efectiva),
            'tramos_caidas': tramos(caidas), 'tramos_sin_dato_interior': tramos(sin_dato - borde)}


class Command(BaseCommand):
    help = 'KPI-05: disponibilidad dentro de las ventanas en que la EC2 estuvo encendida (por defecto, el mes en curso)'

    def add_arguments(self, parser):
        parser.add_argument('--instancia', required=True, help='Id de la EC2 (i-...), la que ejecuta el monitor')
        parser.add_argument('--desde', type=date.fromisoformat, help='AAAA-MM-DD (por defecto, día 1 del mes)')
        parser.add_argument('--hasta', type=date.fromisoformat, help='AAAA-MM-DD, incluido (por defecto, hoy)')
        parser.add_argument('--detalle', action='store_true', help='Lista los tramos de caída y de minutos sin dato')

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
            return
        self.stdout.write(f'    con HealthDeep = 0 (caída): {r["caidas"]} min')
        self.stdout.write(f'    sin dato al encender o apagar el laboratorio: {r["sin_dato_borde"]} min '
                          f'en {r["sesiones"]} sesiones')
        self.stdout.write(f'    sin dato en medio de una sesión: {r["sin_dato_interior"]} min')
        self.stdout.write(f'  Disponibilidad bruta: {r["tasa"]} %')
        estado = 'cumple' if r['tasa_efectiva'] >= META else 'no cumple'
        self.stdout.write(f'  Disponibilidad sin arranque ni apagado ({r["ventana_efectiva"]} min): '
                          f'{r["tasa_efectiva"]} % ({estado})')
        if opciones['detalle']:
            for titulo, lista in (('Caídas', r['tramos_caidas']), ('Sin dato en medio de una sesión',
                                                                  r['tramos_sin_dato_interior'])):
                self.stdout.write(f'  {titulo}:' + ('' if lista else ' ninguno'))
                for desde_t, hasta_t, n in lista:
                    self.stdout.write(f'    {desde_t:%Y-%m-%d %H:%M} a {hasta_t:%H:%M} UTC ({n} min)')
