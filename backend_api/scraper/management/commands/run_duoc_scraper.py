from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from scrapy import signals
from scrapy.crawler import CrawlerProcess

from scraper.duoc.carga import CUOTAS_POR_SEMESTRE, MINIMO_CARRERAS, cargar_items, obtener_institucion, validar_items
from scraper.duoc.spider import DuocSpider
from scraper.etl import (
    TASA_MINIMA_EXITO, avisar_lote, cerrar_lote, registrar_cobertura, cerrar_lotes_colgados, crear_cliente_s3, describir_error,
    motivo_para_omitir, retirar_ofertas_obsoletas, revisar_aranceles, subir_json_crudo, tasa_exito,
)
from scraper.mallas_pdf import generar_mallas_pdf, ruta_chrome
from scraper.models import LoteScrapingS3


FUENTE_N_REF = 'Sitemap de carreras de duoc.cl (wp-sitemap-posts-carrera_post_type-1.xml)'


class Command(BaseCommand):
    help = 'Extrae con Scrapy el catálogo de Duoc UC, guarda el crudo en S3, valida y carga las ofertas en PostgreSQL'

    def add_arguments(self, parser):
        parser.add_argument('--limite', type=int, help='Detiene el rastreo tras esta cantidad de páginas')
        parser.add_argument(
            '--cuotas-semestre', type=int, default=CUOTAS_POR_SEMESTRE,
            help='Cuotas mensuales del arancel semestral (Duoc publica una cuota; 0 = no calcular semestral ni anual)',
        )
        parser.add_argument(
            '--si-desactualizado', type=int, metavar='DIAS',
            help='Solo extrae si no hay un lote con carga en estos días ni otro intento en las últimas 24 h (cron cada hora)',
        )
        parser.add_argument('--sin-pdf', action='store_true', help='No imprime en PDF las mallas nuevas o cambiadas')

    def extraer(self, limite):
        items = []

        # Scrapy guarda una referencia débil al receptor: debe ser una función con nombre
        def guardar_item(item, **_):
            items.append(dict(item))

        proceso = CrawlerProcess({'CLOSESPIDER_ITEMCOUNT': limite or 0})
        crawler = proceso.create_crawler(DuocSpider)
        crawler.signals.connect(guardar_item, signal=signals.item_scraped)
        proceso.crawl(crawler)
        proceso.start(install_signal_handlers=False)
        self.inventario = crawler.spider.inventario if crawler.spider else set()
        return items

    def respaldar_en_s3(self, items):
        """Sube mallas y JSON crudo. Un fallo de S3 no invalida los datos extraídos."""
        try:
            s3_client = crear_cliente_s3()
            for item in items:
                html = item.pop('malla_html', None)
                if html:
                    ruta = f"mallas/duoc/{item['url'].rstrip('/').rsplit('/', 1)[-1]}.html"
                    s3_client.put_object(
                        Bucket=settings.AWS_STORAGE_BUCKET_NAME,
                        Key=ruta,
                        Body=html.encode('utf-8'),
                        ContentType='text/html; charset=utf-8',
                    )
                    item['malla_s3'] = ruta
            ruta_json = subir_json_crudo(s3_client, items, 'duoc')
            self.stdout.write(self.style.SUCCESS(f'[OK] Mallas y JSON crudo en S3: {ruta_json}'))
            return ruta_json
        except Exception as e:
            for item in items:
                item.pop('malla_html', None)
            self.stdout.write(self.style.WARNING(f'[!] No se pudo completar el respaldo en S3: {e}'))
            return None

    def handle(self, *args, **kwargs):
        institucion = obtener_institucion()
        if kwargs['si_desactualizado'] is not None:
            motivo = motivo_para_omitir(institucion, kwargs['si_desactualizado'])
            if motivo:
                # Cron lo ejecuta cada hora: el aviso solo se muestra con -v 2 para no llenar el log
                if kwargs['verbosity'] > 1:
                    self.stdout.write(f'Duoc UC al día, no se extrae: {motivo}.')
                return

        self.stdout.write(self.style.WARNING('Iniciando extracción de Duoc UC con Scrapy...'))
        self.inventario = set()  # lo llena extraer() con el sitemap (KPI-01)
        items = self.extraer(kwargs['limite'])

        colgados = cerrar_lotes_colgados(institucion)
        if colgados:
            self.stdout.write(self.style.WARNING(f'[*] {colgados} lote(s) interrumpido(s) marcados como ERROR.'))
        lote = LoteScrapingS3.objects.create(institucion=institucion, estado_etl='EN_PROCESO')
        lote.s3_url_json_raw = self.respaldar_en_s3(items)
        lote.save(update_fields=['s3_url_json_raw'])

        validas, errores = validar_items(items)
        total = sum(1 for item in items if item['tipo'] == 'carrera')
        tasa = tasa_exito(len(validas), total)
        self.stdout.write(f'Extraídas {total} carreras, válidas {len(validas)} ({tasa}%).')
        for error in errores:
            self.stdout.write(self.style.WARNING(f'  [!] {error}'))

        rastreo_completo = not kwargs['limite']
        if rastreo_completo:
            # Antes de cargar: si el lote se rechaza, la cobertura queda en 0 (no se publicó nada)
            registrar_cobertura(lote, self.inventario, [], FUENTE_N_REF)
        if rastreo_completo and (len(validas) < MINIMO_CARRERAS or tasa < TASA_MINIMA_EXITO):
            cerrar_lote(lote, 'ERROR', len(validas), total, errores=errores)
            avisar_lote(lote)
            # Código de salida 1: el log de cron y quien lo ejecute a mano ven que falló
            raise CommandError(
                f'Lote {lote.id} rechazado ({len(validas)} carreras válidas, {tasa} %): posible cambio en el sitio. '
                'No se modifican los datos publicados.'
            )

        try:
            ids_vigentes = cargar_items(items, institucion, lote, kwargs['cuotas_semestre'])
        except Exception as e:
            cerrar_lote(lote, 'ERROR', 0, total, errores=[*errores, f'Carga: {describir_error(e, 500)}'])
            avisar_lote(lote)
            raise CommandError(f'Lote {lote.id}: falló la carga en PostgreSQL ({describir_error(e)}).') from e

        retiradas = retirar_ofertas_obsoletas(institucion, ids_vigentes) if rastreo_completo else 0
        if rastreo_completo:
            faltantes = registrar_cobertura(lote, self.inventario, [item['url'] for item in validas], FUENTE_N_REF)
            self.stdout.write(f'Cobertura KPI-01: {lote.cobertura} % ({lote.carreras_cargadas}/{lote.n_ref} del sitemap).')
            for url in faltantes:
                self.stdout.write(self.style.WARNING(f'  [!] No cargada: {url}'))
        cerrar_lote(lote, 'COMPLETADO', len(validas), total, len(ids_vigentes), errores)
        sin_arancel = revisar_aranceles(lote)
        if sin_arancel:
            self.stdout.write(self.style.WARNING(f'[!] {len(sin_arancel)} ofertas sin arancel publicado (ver el lote).'))
        self.stdout.write(self.style.SUCCESS(
            f'✅ Lote {lote.id}: {len(validas)} carreras, {len(ids_vigentes)} ofertas, {retiradas} retiradas. KPI-01: {tasa}%.'
        ))
        if not kwargs['sin_pdf']:
            self.imprimir_mallas(institucion)

    def imprimir_mallas(self, institucion):
        """Mallas descargables en PDF (solo las nuevas o cambiadas). Un fallo aquí no afecta al lote ya cargado."""
        if not ruta_chrome():
            self.stdout.write(self.style.WARNING('[!] Sin Chrome: no se generan las mallas en PDF.'))
            return
        try:
            subidas, fallidas = generar_mallas_pdf(
                crear_cliente_s3(), settings.AWS_STORAGE_BUCKET_NAME, institucion, avisar=self.stdout.write,
            )
            self.stdout.write(f'Mallas en PDF: {subidas} nuevas, {len(fallidas)} fallidas.')
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'[!] No se pudieron generar las mallas en PDF: {e}'))
