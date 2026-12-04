"""Traslado de Mi Ayudante a otra cuenta de AWS (Learner Lab) sin perder datos.

El snapshot de RDS no se puede compartir con otra cuenta: está cifrado con la clave administrada aws/rds. Por eso la
base viaja como un respaldo lógico (pg_dump) junto con los archivos del bucket S3 (mallas en PDF y JSON crudos de los
scrapers). Guía completa: infraestructura_aws/TRASLADO.md.

    # En la EC2 de la cuenta ANTIGUA
    manage.py traslado exportar                  # crea /home/ubuntu/traslado-AAAAMMDD-HHMM.tar.gz
    # En la EC2 de la cuenta NUEVA (con el .env ya apuntando a la RDS y al bucket nuevos)
    manage.py traslado importar traslado-AAAAMMDD-HHMM.tar.gz
    manage.py traslado verificar traslado-AAAAMMDD-HHMM.tar.gz   # solo compara, no cambia nada

El paquete contiene datos personales (cuentas, resultados del test, favoritos): se copia solo entre las dos EC2 y el
PC de quien hace el traslado, y se borra al terminar (Ley 21.719, seguridad del tratamiento).
"""
import hashlib
import json
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

from django.apps import apps
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

from scraper.etl import crear_cliente_s3

ARCHIVO_BASE = 'base.dump'
ARCHIVO_CONTEOS = 'conteos.json'
ARCHIVO_MANIFIESTO = 'manifiesto.json'
CARPETA_S3 = 's3'
# pg_dump 17 o superior escribe "SET transaction_timeout", que PostgreSQL 16 no conoce; pg_restore lo informa como
# error y sigue. Es el único error que se acepta al restaurar.
ERRORES_TOLERADOS = ('unrecognized configuration parameter "transaction_timeout"',)


def conteos_por_modelo():
    """Filas de cada tabla de Django, para comprobar que llegaron todas."""
    tablas = connection.introspection.table_names()
    conteos = {}
    for modelo in apps.get_models(include_auto_created=True):
        tabla = modelo._meta.db_table
        if modelo._meta.managed and not modelo._meta.proxy and tabla in tablas:
            conteos[tabla] = modelo._base_manager.count()
    return dict(sorted(conteos.items()))


def diferencias(origen, destino):
    """Tablas cuyo número de filas no coincide (o que faltan en el destino)."""
    return {tabla: (filas, destino.get(tabla)) for tabla, filas in origen.items() if destino.get(tabla) != filas}


def ruta_local_segura(base, clave):
    """Ruta local de un objeto S3 dentro de base; rechaza claves que intentan salir de la carpeta."""
    partes = PurePosixPath(clave).parts
    if not partes or clave.startswith('/') or '..' in partes:
        raise CommandError(f'Clave de S3 no válida en el paquete: {clave!r}')
    return Path(base, *partes)


def errores_de_restauracion(stderr):
    """Líneas de error de pg_restore que no están en la lista de tolerados."""
    return [linea for linea in stderr.splitlines()
            if 'error:' in linea.lower() and not any(t in linea for t in ERRORES_TOLERADOS)
            and 'errors ignored on restore' not in linea]


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, 'rb') as archivo:
        for bloque in iter(lambda: archivo.read(1 << 20), b''):
            h.update(bloque)
    return h.hexdigest()


def entorno_pg():
    db = settings.DATABASES['default']
    entorno = dict(os.environ, PGPASSWORD=db['PASSWORD'] or '')
    argumentos = ['-h', db['HOST'] or 'localhost', '-p', str(db.get('PORT') or 5432), '-U', db['USER'], '-d', db['NAME']]
    return entorno, argumentos


def ejecutar(comando, entorno):
    try:
        return subprocess.run(comando, env=entorno, capture_output=True, text=True, check=False)
    except FileNotFoundError as e:
        raise CommandError(f'No se encontró {comando[0]}: instala postgresql-client en la EC2') from e


class Command(BaseCommand):
    help = 'Exporta o importa la base y los archivos de S3 para trasladar el sistema a otra cuenta de AWS'

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest='accion', required=True)
        exp = sub.add_parser('exportar', help='Respalda la base, los conteos y el bucket en un .tar.gz')
        exp.add_argument('--destino', default='/home/ubuntu', help='Carpeta donde queda el paquete')
        exp.add_argument('--sin-s3', action='store_true', help='No descarga el bucket (solo la base)')
        for nombre, ayuda in (('importar', 'Restaura el paquete en la base y el bucket de esta cuenta'),
                              ('verificar', 'Compara los conteos del paquete con la base actual')):
            p = sub.add_parser(nombre, help=ayuda)
            p.add_argument('paquete', help='Ruta del traslado-*.tar.gz')
            if nombre == 'importar':
                p.add_argument('--sin-s3', action='store_true', help='No sube los archivos al bucket')
                p.add_argument('--si', action='store_true', help='No pide confirmación (reemplaza la base actual)')

    def handle(self, *args, **opciones):
        getattr(self, opciones['accion'])(opciones)

    # ---------------------------------------------------------------- exportar
    def exportar(self, opciones):
        sello = timezone.localtime().strftime('%Y%m%d-%H%M')
        destino = Path(opciones['destino'])
        paquete = destino / f'traslado-{sello}.tar.gz'
        with tempfile.TemporaryDirectory(dir=destino) as tmp:
            carpeta = Path(tmp)
            entorno, args_pg = entorno_pg()
            self.stdout.write('1/3 Respaldando la base con pg_dump...')
            r = ejecutar(['pg_dump', *args_pg, '-Fc', '--no-owner', '--no-privileges',
                          '-f', str(carpeta / ARCHIVO_BASE)], entorno)
            if r.returncode != 0:
                raise CommandError(f'pg_dump falló: {r.stderr.strip()}')
            conteos = conteos_por_modelo()
            (carpeta / ARCHIVO_CONTEOS).write_text(json.dumps(conteos, indent=2, ensure_ascii=False))
            self.stdout.write(f'    {sum(conteos.values())} filas en {len(conteos)} tablas')

            objetos, bytes_s3 = 0, 0
            if not opciones['sin_s3']:
                self.stdout.write(f'2/3 Descargando el bucket {settings.AWS_STORAGE_BUCKET_NAME}...')
                s3 = crear_cliente_s3()
                for pagina in s3.get_paginator('list_objects_v2').paginate(Bucket=settings.AWS_STORAGE_BUCKET_NAME):
                    for obj in pagina.get('Contents', []):
                        local = ruta_local_segura(carpeta / CARPETA_S3, obj['Key'])
                        local.parent.mkdir(parents=True, exist_ok=True)
                        s3.download_file(settings.AWS_STORAGE_BUCKET_NAME, obj['Key'], str(local))
                        objetos, bytes_s3 = objetos + 1, bytes_s3 + obj['Size']
                self.stdout.write(f'    {objetos} archivos ({bytes_s3 / 1e6:.1f} MB)')
            else:
                self.stdout.write('2/3 Bucket omitido (--sin-s3)')

            manifiesto = {
                'creado': timezone.now().isoformat(), 'base_sha256': sha256(carpeta / ARCHIVO_BASE),
                'bucket_origen': settings.AWS_STORAGE_BUCKET_NAME, 'objetos_s3': objetos, 'bytes_s3': bytes_s3,
                'filas': sum(conteos.values()),
            }
            (carpeta / ARCHIVO_MANIFIESTO).write_text(json.dumps(manifiesto, indent=2))
            self.stdout.write('3/3 Empaquetando...')
            with tarfile.open(paquete, 'w:gz') as tar:
                for elemento in sorted(carpeta.iterdir()):
                    tar.add(elemento, arcname=elemento.name)
        paquete.chmod(0o600)  # contiene datos personales
        self.stdout.write(self.style.SUCCESS(f'Paquete listo: {paquete} ({paquete.stat().st_size / 1e6:.1f} MB)'))

    # ---------------------------------------------------------------- importar / verificar
    def abrir(self, ruta, carpeta):
        try:
            with tarfile.open(ruta, 'r:gz') as tar:
                tar.extractall(carpeta, filter='data')  # el filtro rechaza rutas absolutas, .. y enlaces
        except (OSError, tarfile.TarError) as e:
            raise CommandError(f'No se pudo abrir el paquete {ruta}: {e}') from e
        manifiesto = json.loads((carpeta / ARCHIVO_MANIFIESTO).read_text())
        if sha256(carpeta / ARCHIVO_BASE) != manifiesto['base_sha256']:
            raise CommandError('El respaldo de la base está dañado (el SHA-256 no coincide): vuelve a copiar el paquete')
        return manifiesto, json.loads((carpeta / ARCHIVO_CONTEOS).read_text())

    def comparar(self, conteos_origen):
        faltan = diferencias(conteos_origen, conteos_por_modelo())
        if faltan:
            for tabla, (antes, ahora) in faltan.items():
                self.stdout.write(self.style.ERROR(f'    {tabla}: {antes} en el origen, {ahora} aquí'))
            raise CommandError(f'{len(faltan)} tablas no coinciden con el origen')
        self.stdout.write(self.style.SUCCESS(
            f'Conteos idénticos al origen: {sum(conteos_origen.values())} filas en {len(conteos_origen)} tablas'))

    def verificar(self, opciones):
        with tempfile.TemporaryDirectory() as tmp:
            _, conteos = self.abrir(opciones['paquete'], Path(tmp))
            self.comparar(conteos)

    def importar(self, opciones):
        db = settings.DATABASES['default']
        if not opciones['si']:
            respuesta = input(f'Se reemplazará la base {db["NAME"]} en {db["HOST"]}. Escribe "si" para seguir: ')
            if respuesta.strip().lower() != 'si':
                raise CommandError('Importación cancelada')
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            manifiesto, conteos = self.abrir(opciones['paquete'], carpeta)
            self.stdout.write(f'Paquete del {manifiesto["creado"]}: {manifiesto["filas"]} filas, '
                              f'{manifiesto["objetos_s3"]} archivos de {manifiesto["bucket_origen"]}')

            entorno, args_pg = entorno_pg()
            self.stdout.write('1/4 Restaurando la base con pg_restore...')
            connection.close()  # que Django no tenga la base abierta mientras se reemplazan las tablas
            # Sin --single-transaction: un SET desconocido (ver ERRORES_TOLERADOS) abortaría toda la restauración.
            # Si algo más falla, el paso 3 lo detecta y se puede repetir el comando (--clean reemplaza lo restaurado).
            r = ejecutar(['pg_restore', *args_pg, '--clean', '--if-exists', '--no-owner', '--no-privileges',
                          str(carpeta / ARCHIVO_BASE)], entorno)
            graves = errores_de_restauracion(r.stderr)
            if r.returncode != 0 and graves:
                raise CommandError('pg_restore falló:\n' + '\n'.join(graves[:20]))

            if not opciones['sin_s3'] and (carpeta / CARPETA_S3).exists():
                destino = settings.AWS_STORAGE_BUCKET_NAME
                self.stdout.write(f'2/4 Subiendo los archivos al bucket {destino}...')
                s3, subidos = crear_cliente_s3(), 0
                for local in sorted(p for p in (carpeta / CARPETA_S3).rglob('*') if p.is_file()):
                    clave = local.relative_to(carpeta / CARPETA_S3).as_posix()
                    s3.upload_file(str(local), destino, clave)
                    subidos += 1
                if subidos != manifiesto['objetos_s3']:
                    raise CommandError(f'Se subieron {subidos} archivos de {manifiesto["objetos_s3"]}')
                self.stdout.write(f'    {subidos} archivos')
            else:
                self.stdout.write('2/4 Bucket omitido')

            self.stdout.write('3/4 Comparando las filas con el origen...')
            self.comparar(conteos)
            self.stdout.write('4/4 Aplicando migraciones posteriores al respaldo (si las hay)...')
            call_command('migrate', interactive=False, verbosity=1)
            call_command('createcachetable')
        self.stdout.write(self.style.SUCCESS(
            'Importación completa. Reinicia Gunicorn (sudo systemctl restart gunicorn) y borra el paquete.'))

