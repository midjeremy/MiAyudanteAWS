"""Snapshot de RDS antes de migrar en el despliegue y KPI-05 dentro de las ventanas de operación."""
from datetime import datetime, timedelta, timezone as tz
from io import StringIO
from unittest import mock

from botocore.exceptions import ClientError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from scraper.management.commands import reporte_disponibilidad, respaldo_previo_despliegue as respaldo

MODULO = 'scraper.management.commands.respaldo_previo_despliegue'


def rds_falso(snapshots=()):
    rds = mock.Mock()
    rds.get_paginator.return_value.paginate.return_value = [{'DBInstances': [
        {'DBInstanceIdentifier': 'otra-db', 'Endpoint': {'Address': 'otra.rds.amazonaws.com'}},
        {'DBInstanceIdentifier': 'miayudante-db', 'Endpoint': {'Address': 'db.rds.amazonaws.com'}},
    ]}]
    rds.describe_db_snapshots.return_value = {'DBSnapshots': list(snapshots)}
    return rds


class RespaldoPrevioTests(SimpleTestCase):
    def ejecutar(self, rds, pendientes, *args):
        salida = StringIO()
        with mock.patch(f'{MODULO}.migraciones_pendientes', return_value=pendientes), \
             mock.patch(f'{MODULO}.cliente_rds', return_value=rds), \
             mock.patch.dict('django.conf.settings.DATABASES', {'default': {'HOST': 'db.rds.amazonaws.com'}}):
            call_command('respaldo_previo_despliegue', *args, stdout=salida)
        return salida.getvalue()

    def test_sin_migraciones_no_crea_snapshot(self):
        rds = rds_falso()
        self.assertIn('no se requiere', self.ejecutar(rds, []))
        rds.create_db_snapshot.assert_not_called()

    def test_con_migraciones_crea_y_espera_el_snapshot_de_la_base_correcta(self):
        rds = rds_falso()
        salida = self.ejecutar(rds, ['Test_Ikigai.0003_intentos_del_test'])
        kwargs = rds.create_db_snapshot.call_args.kwargs
        self.assertEqual(kwargs['DBInstanceIdentifier'], 'miayudante-db')
        self.assertTrue(kwargs['DBSnapshotIdentifier'].startswith(respaldo.PREFIJO))
        rds.get_waiter.assert_called_with('db_snapshot_available')
        self.assertIn('Se puede migrar', salida)

    def test_si_falla_detiene_el_despliegue(self):
        rds = rds_falso()
        rds.create_db_snapshot.side_effect = ClientError({'Error': {'Code': 'AccessDenied', 'Message': 'no'}}, 'Create')
        with self.assertRaisesMessage(CommandError, 'Despliegue detenido antes de migrar'):
            self.ejecutar(rds, ['x.0001'])

    def test_conserva_solo_los_ultimos(self):
        base = datetime(2026, 11, 1, tzinfo=tz.utc)
        previos = [{'DBSnapshotIdentifier': f'{respaldo.PREFIJO}{i}', 'Status': 'available',
                    'SnapshotCreateTime': base + timedelta(days=i)} for i in range(5)]
        otro = {'DBSnapshotIdentifier': 'manual-del-equipo', 'Status': 'available', 'SnapshotCreateTime': base}
        rds = rds_falso([*previos, otro])
        self.ejecutar(rds, ['x.0001'], '--conservar', '3')
        borrados = [c.kwargs['DBSnapshotIdentifier'] for c in rds.delete_db_snapshot.call_args_list]
        self.assertEqual(sorted(borrados), [f'{respaldo.PREFIJO}0', f'{respaldo.PREFIJO}1'])


class DisponibilidadTests(SimpleTestCase):
    def test_solo_cuenta_los_minutos_con_la_ec2_encendida(self):
        t0 = datetime(2026, 11, 20, 14, 0, tzinfo=tz.utc)
        cw = mock.Mock()

        def estadisticas(**kw):
            if kw['Namespace'] == 'AWS/EC2':  # EC2 encendida 14:00-14:59 (12 puntos de 5 min)
                return {'Datapoints': [{'Timestamp': t0 + timedelta(minutes=5 * i), 'SampleCount': 5} for i in range(12)]}
            # Monitor: OK 50 minutos, 5 fallidos y 5 sin dato dentro de la ventana; además puntos fuera de ella
            puntos = [{'Timestamp': t0 + timedelta(minutes=m), 'Minimum': 1} for m in range(50)]
            puntos += [{'Timestamp': t0 + timedelta(minutes=m), 'Minimum': 0} for m in range(50, 55)]
            puntos += [{'Timestamp': t0 + timedelta(hours=3), 'Minimum': 1}]
            return {'Datapoints': puntos}

        cw.get_metric_statistics.side_effect = estadisticas
        r = reporte_disponibilidad.calcular(cw, 'i-123', t0, t0 + timedelta(hours=6))
        self.assertEqual((r['ventana'], r['disponibles'], r['no_disponibles']), (60, 50, 10))
        self.assertEqual(r['tasa'], 83.33)
