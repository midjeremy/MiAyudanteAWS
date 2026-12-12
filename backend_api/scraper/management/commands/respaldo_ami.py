"""Control de cambios (paso 5): imagen (AMI) de la EC2 antes de un despliegue.

Complementa a respaldo_previo_despliegue (snapshot de RDS): la AMI guarda el disco del servidor (sistema, Nginx,
PHP, venv y .env), así que un cambio mayor que rompa el servidor se revierte lanzando una instancia desde ella.
Se crea sin reiniciar la EC2 (NoReboot) y no se espera a que termine: AWS toma el estado del disco en el momento
de la llamada. Se conservan las últimas imágenes previas al despliegue y se borran las más antiguas (con sus
snapshots de EBS, que son lo que cuesta).

El deploy lo ejecuta solo si la variable AMI_PREVIA de GitHub vale «true» (Settings > Variables).
"""
import json
import urllib.request

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

PREFIJO = 'miayudante-predeploy-'
IMDS = 'http://169.254.169.254/latest'


def instancia_actual():
    """ID de la EC2 donde corre el comando, leído del servicio de metadatos con IMDSv2 (token de sesión)."""
    pedir_token = urllib.request.Request(f'{IMDS}/api/token', method='PUT',
                                         headers={'X-aws-ec2-metadata-token-ttl-seconds': '60'})
    with urllib.request.urlopen(pedir_token, timeout=3) as respuesta:
        token = respuesta.read().decode()
    pedir_doc = urllib.request.Request(f'{IMDS}/dynamic/instance-identity/document',
                                       headers={'X-aws-ec2-metadata-token': token})
    with urllib.request.urlopen(pedir_doc, timeout=3) as respuesta:
        return json.loads(respuesta.read())['instanceId']


def cliente_ec2():
    return boto3.client(
        'ec2',
        aws_access_key_id=getattr(settings, 'AWS_ACCESS_KEY_ID', None),
        aws_secret_access_key=getattr(settings, 'AWS_SECRET_ACCESS_KEY', None),
        aws_session_token=getattr(settings, 'AWS_SESSION_TOKEN', None),
        region_name=getattr(settings, 'AWS_S3_REGION_NAME', None) or 'us-east-1',
    )


def borrar_antiguas(ec2, conservar):
    imagenes = ec2.describe_images(Owners=['self'], Filters=[{'Name': 'name', 'Values': [f'{PREFIJO}*']}])['Images']
    imagenes.sort(key=lambda i: i['CreationDate'], reverse=True)
    borradas = []
    for vieja in imagenes[conservar:]:
        ec2.deregister_image(ImageId=vieja['ImageId'])
        for disco in vieja.get('BlockDeviceMappings', []):
            snapshot = disco.get('Ebs', {}).get('SnapshotId')
            if snapshot:
                ec2.delete_snapshot(SnapshotId=snapshot)
        borradas.append(vieja['Name'])
    return borradas


class Command(BaseCommand):
    help = 'Crea una AMI de la EC2 actual antes del despliegue (sin reiniciarla) y borra las más antiguas'

    def add_arguments(self, parser):
        parser.add_argument('--instancia', help='ID de la EC2 (por defecto, la instancia donde corre el comando)')
        parser.add_argument('--conservar', type=int, default=2, help='Imágenes previas al despliegue que se guardan')

    def handle(self, *args, **opciones):
        try:
            instancia = opciones['instancia'] or instancia_actual()
            ec2 = cliente_ec2()
            nombre = f'{PREFIJO}{timezone.now():%Y%m%d-%H%M%S}'
            respuesta = ec2.create_image(
                InstanceId=instancia, Name=nombre, NoReboot=True,
                Description='Imagen previa a un despliegue (control de cambios, paso 5)',
                TagSpecifications=[{'ResourceType': 'image', 'Tags': [{'Key': 'origen', 'Value': 'despliegue'}]}],
            )
            # La nueva queda en estado «pending»: se cuenta entre las que se conservan
            borradas = borrar_antiguas(ec2, max(1, opciones['conservar']))
        except (BotoCoreError, ClientError, OSError, KeyError, ValueError) as error:
            raise CommandError(f'No se pudo crear la AMI previa: {error}. Despliegue detenido.') from error
        self.stdout.write(self.style.SUCCESS(f'AMI {nombre} ({respuesta["ImageId"]}) en creación desde {instancia}.'))
        if borradas:
            self.stdout.write(f'AMI previas antiguas eliminadas: {", ".join(borradas)}')
