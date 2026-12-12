"""AMI de la EC2 antes del despliegue (control de cambios, paso 5)."""
from io import StringIO
from unittest import mock

from botocore.exceptions import ClientError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from scraper.management.commands import respaldo_ami

MODULO = 'scraper.management.commands.respaldo_ami'


def imagen(dia, snapshot):
    return {'ImageId': f'ami-{dia}', 'Name': f'{respaldo_ami.PREFIJO}202612{dia:02d}',
            'CreationDate': f'2026-12-{dia:02d}T10:00:00.000Z',
            'BlockDeviceMappings': [{'DeviceName': '/dev/sda1', 'Ebs': {'SnapshotId': snapshot}}]}


class RespaldoAmiTests(SimpleTestCase):
    def ejecutar(self, ec2, *args, instancia='i-0abc'):
        salida = StringIO()
        with mock.patch(f'{MODULO}.cliente_ec2', return_value=ec2), \
             mock.patch(f'{MODULO}.instancia_actual', return_value=instancia):
            call_command('respaldo_ami', *args, stdout=salida)
        return salida.getvalue()

    def test_crea_la_imagen_sin_reiniciar_la_instancia_actual(self):
        ec2 = mock.Mock()
        ec2.create_image.return_value = {'ImageId': 'ami-nueva'}
        ec2.describe_images.return_value = {'Images': []}
        salida = self.ejecutar(ec2)
        kwargs = ec2.create_image.call_args.kwargs
        self.assertEqual(kwargs['InstanceId'], 'i-0abc')
        self.assertTrue(kwargs['NoReboot'])
        self.assertTrue(kwargs['Name'].startswith(respaldo_ami.PREFIJO))
        self.assertIn('ami-nueva', salida)

    def test_borra_las_antiguas_con_sus_snapshots(self):
        ec2 = mock.Mock()
        ec2.create_image.return_value = {'ImageId': 'ami-nueva'}
        ec2.describe_images.return_value = {'Images': [imagen(1, 'snap-1'), imagen(3, 'snap-3'), imagen(2, 'snap-2')]}
        self.ejecutar(ec2, '--conservar', '2')
        ec2.deregister_image.assert_called_once_with(ImageId='ami-1')
        ec2.delete_snapshot.assert_called_once_with(SnapshotId='snap-1')

    def test_si_falla_detiene_el_despliegue(self):
        ec2 = mock.Mock()
        ec2.create_image.side_effect = ClientError({'Error': {'Code': 'UnauthorizedOperation', 'Message': 'no'}},
                                                   'CreateImage')
        with self.assertRaisesMessage(CommandError, 'Despliegue detenido'):
            self.ejecutar(ec2)

    def test_lee_la_instancia_con_imdsv2(self):
        respuestas = [mock.MagicMock(), mock.MagicMock()]
        respuestas[0].__enter__.return_value.read.return_value = b'token-123'
        respuestas[1].__enter__.return_value.read.return_value = b'{"instanceId": "i-0def"}'
        with mock.patch(f'{MODULO}.urllib.request.urlopen', side_effect=respuestas) as abrir:
            self.assertEqual(respaldo_ami.instancia_actual(), 'i-0def')
        token, documento = (llamada.args[0] for llamada in abrir.call_args_list)
        self.assertEqual(token.get_method(), 'PUT')
        self.assertEqual(documento.get_header('X-aws-ec2-metadata-token'), 'token-123')
