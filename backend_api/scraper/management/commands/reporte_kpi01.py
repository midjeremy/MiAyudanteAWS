"""KPI-01 / CP-12 (ID 54): cobertura del ETL contra el inventario de referencia (N_ref) del portal."""
from django.core.management.base import BaseCommand, CommandError

from scraper.etl import TASA_MINIMA_EXITO
from scraper.models import Institucion, LoteScrapingS3


class Command(BaseCommand):
    help = 'Muestra la cobertura (KPI-01) del último lote completo de cada institución, o de los lotes indicados'

    def add_arguments(self, parser):
        parser.add_argument('--lote', type=int, action='append', help='Id de un lote (repetible)')
        parser.add_argument('--faltantes', action='store_true', help='Lista las carreras del inventario no cargadas')

    def handle(self, *args, **opciones):
        if opciones['lote']:
            lotes = list(LoteScrapingS3.objects.select_related('institucion').filter(id__in=opciones['lote']))
            if not lotes:
                raise CommandError('No existe ninguno de esos lotes.')
        else:
            lotes = [
                lote for institucion in Institucion.objects.order_by('nombre')
                if (lote := LoteScrapingS3.objects.filter(institucion=institucion, n_ref__isnull=False)
                    .order_by('-fecha_extraccion').first())
            ]
            if not lotes:
                self.stdout.write('Todavía no hay lotes completos con inventario de referencia (N_ref).')
                return

        self.stdout.write(f'KPI-01: cobertura = carreras cargadas / N_ref (meta ≥ {TASA_MINIMA_EXITO} %)\n')
        for lote in lotes:
            self.stdout.write(f'{lote.institucion.nombre}: lote {lote.id} del {lote.fecha_extraccion:%d-%m-%Y %H:%M} UTC, {lote.estado_etl}')
            if lote.n_ref is None:
                self.stdout.write('  Sin inventario: lote parcial (--limite o --carrera).\n')
                continue
            cumple = lote.cobertura is not None and lote.cobertura >= TASA_MINIMA_EXITO
            self.stdout.write(f'  N_ref: {lote.n_ref} ({lote.fuente_n_ref})')
            self.stdout.write(f'  Cargadas: {lote.carreras_cargadas}; ofertas: {lote.total_ofertas}')
            self.stdout.write(f'  Cobertura: {lote.cobertura} % → ' + (
                self.style.SUCCESS('CUMPLE') if cumple else self.style.ERROR('NO CUMPLE')))
            faltantes = [url for url in lote.faltantes.splitlines() if url]
            self.stdout.write(f'  Faltantes: {len(faltantes)}')
            if opciones['faltantes']:
                for url in faltantes:
                    self.stdout.write(f'    - {url}')
            self.stdout.write('')
