"""KPI-04: tasa de finalización del test = intentos terminados ÷ intentos iniciados × 100 (misma población)."""
from datetime import date, datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, Q
from django.utils import timezone

from Test_Ikigai.models import IntentoTest

META = 80


def calcular(desde, hasta):
    """Iniciados y terminados entre dos fechas (incluidas). Un intento se cuenta en el período en que se inició."""
    inicio = timezone.make_aware(datetime.combine(desde, time.min))
    fin = timezone.make_aware(datetime.combine(hasta + timedelta(days=1), time.min))
    filas = IntentoTest.objects.filter(iniciado_en__gte=inicio, iniciado_en__lt=fin).aggregate(
        iniciados=Count('id'), terminados=Count('id', filter=Q(terminado_en__isnull=False)),
        iniciados_con_sesion=Count('id', filter=Q(con_sesion=True)),
        terminados_con_sesion=Count('id', filter=Q(con_sesion=True, terminado_en__isnull=False)),
    )
    filas['tasa'] = round(filas['terminados'] / filas['iniciados'] * 100, 1) if filas['iniciados'] else None
    return filas


class Command(BaseCommand):
    help = 'KPI-04: tasa de finalización del test Ikigai en un período (por defecto, el mes en curso)'

    def add_arguments(self, parser):
        parser.add_argument('--desde', type=date.fromisoformat, help='AAAA-MM-DD (por defecto, día 1 del mes)')
        parser.add_argument('--hasta', type=date.fromisoformat, help='AAAA-MM-DD (por defecto, hoy)')

    def handle(self, *args, **opciones):
        hoy = timezone.localdate()
        desde = opciones['desde'] or hoy.replace(day=1)
        hasta = opciones['hasta'] or hoy
        if desde > hasta:
            raise CommandError('--desde no puede ser posterior a --hasta')
        r = calcular(desde, hasta)
        self.stdout.write(f'KPI-04 del {desde} al {hasta} (meta: {META} % o más)')
        self.stdout.write(f'  Intentos iniciados: {r["iniciados"]} (con sesión: {r["iniciados_con_sesion"]})')
        self.stdout.write(f'  Intentos terminados: {r["terminados"]} (con sesión: {r["terminados_con_sesion"]})')
        if r['tasa'] is None:
            self.stdout.write('  Tasa: sin intentos en el período')
        else:
            estado = 'cumple' if r['tasa'] >= META else 'no cumple'
            self.stdout.write(f'  Tasa de finalización: {r["tasa"]} % ({estado})')
