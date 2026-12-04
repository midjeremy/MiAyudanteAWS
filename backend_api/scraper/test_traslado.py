import io
import json
import tarfile
import tempfile
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TransactionTestCase, override_settings

from scraper.management.commands import traslado


class AyudantesTrasladoTests(SimpleTestCase):
    def test_ruta_local_segura_rechaza_salir_de_la_carpeta(self):
        base = Path('/tmp/paquete')
        self.assertEqual(traslado.ruta_local_segura(base, 'mallas/duoc/a.pdf'), base / 'mallas' / 'duoc' / 'a.pdf')
        for clave in ('../etc/passwd', 'a/../../b', '/absoluta', ''):
            with self.assertRaises(CommandError, msg=clave):
                traslado.ruta_local_segura(base, clave)

    def test_errores_de_restauracion_tolera_solo_transaction_timeout(self):
        stderr = ('pg_restore: error: could not execute query: ERROR:  unrecognized configuration parameter '
                  '"transaction_timeout"\npg_restore: warning: errors ignored on restore: 1\n')
        self.assertEqual(traslado.errores_de_restauracion(stderr), [])
        grave = 'pg_restore: error: could not execute query: ERROR:  relation "x" does not exist'
        self.assertEqual(traslado.errores_de_restauracion(stderr + grave), [grave])

    def test_diferencias_detecta_filas_y_tablas_faltantes(self):
        origen = {'a': 3, 'b': 0, 'c': 5}
        self.assertEqual(traslado.diferencias(origen, {'a': 3, 'b': 0, 'c': 5}), {})
        self.assertEqual(traslado.diferencias(origen, {'a': 2, 'b': 0}), {'a': (3, 2), 'c': (5, None)})


class S3Falso:
    """Cliente mínimo de S3 en memoria: list_objects_v2 paginado, download_file y upload_file."""

    def __init__(self, objetos=None):
        self.objetos = dict(objetos or {})

    def get_paginator(self, _nombre):
        objetos = self.objetos
        return mock.Mock(paginate=lambda Bucket: [
            {'Contents': [{'Key': k, 'Size': len(v)} for k, v in objetos.items()]}])

    def download_file(self, _bucket, clave, destino):
        Path(destino).write_bytes(self.objetos[clave])

    def upload_file(self, origen, _bucket, clave):
        self.objetos[clave] = Path(origen).read_bytes()


def pg_falso(comando, entorno):
    """pg_dump escribe un archivo; pg_restore no hace nada (la base de pruebas ya tiene los datos)."""
    if comando[0] == 'pg_dump':
        Path(comando[comando.index('-f') + 1]).write_bytes(b'PGDMP respaldo de prueba')
    return mock.Mock(returncode=0, stderr='')


@override_settings(AWS_STORAGE_BUCKET_NAME='bucket-de-prueba')
class ExportarImportarTests(TransactionTestCase):
    # TransactionTestCase: importar cierra la conexión antes de pg_restore, como en producción.
    # serialized_rollback devuelve los datos de las migraciones (preguntas del test) para las demás pruebas.
    serialized_rollback = True
    def exportar(self, carpeta, s3):
        with mock.patch.object(traslado, 'ejecutar', side_effect=pg_falso), \
                mock.patch.object(traslado, 'crear_cliente_s3', return_value=s3):
            call_command('traslado', 'exportar', '--destino', carpeta, stdout=io.StringIO())
        return next(Path(carpeta).glob('traslado-*.tar.gz'))

    def test_exportar_e_importar_llevan_la_base_y_los_archivos(self):
        origen = S3Falso({'mallas/duoc/informatica.pdf': b'%PDF-1', 'raw/inacap/2026.json': b'{}'})
        destino = S3Falso()
        with tempfile.TemporaryDirectory() as carpeta:
            paquete = self.exportar(carpeta, origen)
            self.assertEqual(paquete.stat().st_mode & 0o777, 0o600)  # datos personales: solo el dueño lo lee
            with tarfile.open(paquete) as tar:
                nombres = set(tar.getnames())
                manifiesto = json.load(tar.extractfile('manifiesto.json'))
            self.assertTrue({'base.dump', 'conteos.json', 'manifiesto.json', 's3/mallas/duoc/informatica.pdf'}
                            <= nombres)
            self.assertEqual(manifiesto['objetos_s3'], 2)

            with mock.patch.object(traslado, 'ejecutar', side_effect=pg_falso), \
                    mock.patch.object(traslado, 'crear_cliente_s3', return_value=destino):
                salida = io.StringIO()
                call_command('traslado', 'importar', str(paquete), '--si', stdout=salida)
        self.assertEqual(destino.objetos, origen.objetos)
        self.assertIn('Conteos idénticos al origen', salida.getvalue())

    def test_importar_rechaza_un_respaldo_danado(self):
        with tempfile.TemporaryDirectory() as carpeta:
            paquete = self.exportar(carpeta, S3Falso())
            # Se reescribe el paquete con un base.dump distinto al del manifiesto
            extraido = Path(carpeta, 'x')
            with tarfile.open(paquete) as tar:
                tar.extractall(extraido, filter='data')
            (extraido / 'base.dump').write_bytes(b'otro contenido')
            with tarfile.open(paquete, 'w:gz') as tar:
                for elemento in extraido.iterdir():
                    tar.add(elemento, arcname=elemento.name)
            with mock.patch.object(traslado, 'ejecutar', side_effect=pg_falso):
                with self.assertRaisesMessage(CommandError, 'dañado'):
                    call_command('traslado', 'importar', str(paquete), '--si', '--sin-s3', stdout=io.StringIO())

    def test_verificar_avisa_si_faltan_filas(self):
        with tempfile.TemporaryDirectory() as carpeta:
            paquete = self.exportar(carpeta, S3Falso())
            with mock.patch.object(traslado, 'conteos_por_modelo', return_value={'auth_user': 0}):
                with self.assertRaisesMessage(CommandError, 'no coinciden'):
                    call_command('traslado', 'verificar', str(paquete), stdout=io.StringIO())
