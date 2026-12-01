"""Control de cambios (paso 5): snapshot de RDS antes de aplicar migraciones en un despliegue.

El merge a main despliega solo (GitHub Actions). Si el despliegue trae migraciones pendientes, este comando crea un
snapshot manual de la base y espera a que quede disponible; si no se puede, el despliegue se detiene antes de migrar.
Sin migraciones pendientes no hace nada: el esquema no cambia y el respaldo diario automático de RDS basta (RPO 24 h).
Se conservan los últimos snapshots previos al despliegue y se borran los más antiguos.
"""
import boto3
from botocore.exceptions import BotoCoreError, ClientError, WaiterError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

PREFIJO = 'miayudante-predeploy-'


def migraciones_pendientes():
    executor = MigrationExecutor(connection)
    return [f'{m.app_label}.{m.name}' for m, _ in executor.migration_plan(executor.loader.graph.leaf_nodes())]


def cliente_rds():
    # Mismas credenciales que S3: con AWS_USAR_ROL_INSTANCIA quedan en None y boto3 usa el rol de la EC2
    return boto3.client(
        'rds',
        aws_access_key_id=getattr(settings, 'AWS_ACCESS_KEY_ID', None),
        aws_secret_access_key=getattr(settings, 'AWS_SECRET_ACCESS_KEY', None),
        aws_session_token=getattr(settings, 'AWS_SESSION_TOKEN', None),
        region_name=getattr(settings, 'AWS_S3_REGION_NAME', None) or 'us-east-1',
    )


def instancia_de_la_base(rds, host):
    """Identificador de la instancia RDS cuyo endpoint es el host de la base de datos de Django."""
    for pagina in rds.get_paginator('describe_db_instances').paginate():
        for instancia in pagina['DBInstances']:
            if instancia.get('Endpoint', {}).get('Address') == host:
                return instancia['DBInstanceIdentifier']
    raise CommandError(f'No se encontró la instancia RDS con el endpoint {host}')


def borrar_antiguos(rds, instancia, conservar):
    snapshots = rds.describe_db_snapshots(DBInstanceIdentifier=instancia, SnapshotType='manual')['DBSnapshots']
    previos = sorted((s for s in snapshots if s['DBSnapshotIdentifier'].startswith(PREFIJO)
                      and s.get('Status') == 'available'),
                     key=lambda s: s['SnapshotCreateTime'], reverse=True)
    for viejo in previos[conservar:]:
        rds.delete_db_snapshot(DBSnapshotIdentifier=viejo['DBSnapshotIdentifier'])
    return [s['DBSnapshotIdentifier'] for s in previos[conservar:]]


class Command(BaseCommand):
    help = 'Crea un snapshot de RDS si el despliegue trae migraciones pendientes (control de cambios, paso 5)'

    def add_arguments(self, parser):
        parser.add_argument('--siempre', action='store_true', help='Crea el snapshot aunque no haya migraciones')
        parser.add_argument('--conservar', type=int, default=3, help='Snapshots previos al despliegue que se guardan')
        parser.add_argument('--instancia', help='Identificador de la instancia RDS (por defecto se busca por el host)')
        parser.add_argument('--espera-max', type=int, default=20, help='Minutos máximos de espera del snapshot')

    def handle(self, *args, **opciones):
        pendientes = migraciones_pendientes()
        if not pendientes and not opciones['siempre']:
            self.stdout.write('Sin migraciones pendientes: no se requiere snapshot previo.')
            return
        if pendientes:
            self.stdout.write(f'Migraciones pendientes: {", ".join(pendientes)}')

        try:
            rds = cliente_rds()
            instancia = opciones['instancia'] or instancia_de_la_base(rds, settings.DATABASES['default']['HOST'])
            nombre = f'{PREFIJO}{timezone.now():%Y%m%d-%H%M%S}'
            self.stdout.write(f'Creando el snapshot {nombre} de {instancia}...')
            rds.create_db_snapshot(DBInstanceIdentifier=instancia, DBSnapshotIdentifier=nombre,
                                   Tags=[{'Key': 'origen', 'Value': 'despliegue'}])
            intentos = max(1, opciones['espera_max'] * 2)
            rds.get_waiter('db_snapshot_available').wait(
                DBSnapshotIdentifier=nombre, WaiterConfig={'Delay': 30, 'MaxAttempts': intentos})
            borrados = borrar_antiguos(rds, instancia, opciones['conservar'])
        except (BotoCoreError, ClientError, WaiterError) as error:
            raise CommandError(f'No se pudo crear el snapshot previo: {error}. Despliegue detenido antes de migrar.') from error
        self.stdout.write(self.style.SUCCESS(f'Snapshot {nombre} disponible. Se puede migrar.'))
        if borrados:
            self.stdout.write(f'Snapshots previos antiguos eliminados: {", ".join(borrados)}')
