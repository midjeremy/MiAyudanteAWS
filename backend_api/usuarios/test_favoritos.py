"""Carreras guardadas en la cuenta: sobreviven al cierre de sesión, son de cada titular y se borran con la cuenta."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from scraper.models import Carrera, Institucion, Jornada, OfertaAcademica, Sede

from .models import Consentimiento, Favorito
from .privacidad import VERSION_POLITICA

LOGIN = '/api/v1/auth/login/'
LOGOUT = '/api/v1/auth/logout/'
FAVORITOS = '/api/v1/auth/favoritos/'
MIS_DATOS = '/api/v1/auth/mis-datos/'
CUENTA = '/api/v1/auth/cuenta/'
CLAVE = 'Clave-Segura-2026'


def favorito(oferta_id):
    return f'{FAVORITOS}{oferta_id}/'


class FavoritosTests(TestCase):
    def setUp(self):
        cache.clear()
        Usuario = get_user_model()
        self.ana = Usuario.objects.create_user(username='ana@correo.cl', email='ana@correo.cl', password=CLAVE)
        self.beto = Usuario.objects.create_user(username='beto@correo.cl', email='beto@correo.cl', password=CLAVE)
        for usuario in (self.ana, self.beto):
            Consentimiento.objects.create(usuario=usuario, version_politica=VERSION_POLITICA, declara_edad_minima=True)
        inacap = Institucion.objects.create(nombre='INACAP', codigo='INACAP')
        carrera = Carrera.objects.create(nombre_carrera='Ingeniería en Informática', institucion=inacap)
        jornada = Jornada.objects.create(tipo_jornada='Diurna')
        self.oferta1, self.oferta2 = (
            OfertaAcademica.objects.create(institucion=inacap, carrera=carrera, jornada=jornada,
                                           sede=Sede.objects.create(nombre_sede=nombre, institucion=inacap))
            for nombre in ('Apoquindo', 'Maipú')
        )
        self.cliente = APIClient()

    def iniciar_sesion(self, usuario):
        respuesta = self.cliente.post(LOGIN, {'correo': usuario.email, 'password': CLAVE}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.cliente.credentials(HTTP_AUTHORIZATION=f"Bearer {respuesta.data['access']}")
        return respuesta.data

    def ids(self):
        respuesta = self.cliente.get(FAVORITOS)
        self.assertEqual(respuesta.status_code, 200)
        return set(respuesta.data['ids'])

    def test_requiere_sesion(self):
        self.assertEqual(self.cliente.get(FAVORITOS).status_code, 401)
        self.assertEqual(self.cliente.post(FAVORITOS, {'oferta_id': self.oferta1.id}, format='json').status_code, 401)
        self.assertEqual(self.cliente.delete(favorito(self.oferta1.id)).status_code, 401)

    def test_guardar_y_quitar(self):
        self.iniciar_sesion(self.ana)
        self.assertEqual(self.ids(), set())
        guardado = self.cliente.post(FAVORITOS, {'oferta_id': self.oferta1.id}, format='json')
        self.assertEqual(guardado.status_code, 201)
        self.assertEqual(set(guardado.data['ids']), {self.oferta1.id})
        self.assertEqual(self.cliente.delete(favorito(self.oferta1.id)).status_code, 204)
        self.assertEqual(self.ids(), set())

    def test_guardar_dos_veces_no_duplica(self):
        self.iniciar_sesion(self.ana)
        for _ in range(2):
            self.assertEqual(self.cliente.post(FAVORITOS, {'oferta_id': self.oferta1.id}, format='json').status_code, 201)
        self.assertEqual(Favorito.objects.filter(usuario=self.ana).count(), 1)

    def test_guardar_varias_a_la_vez_ignora_las_que_no_existen(self):
        """Así se suben las guardadas antes de iniciar sesión."""
        self.iniciar_sesion(self.ana)
        respuesta = self.cliente.post(FAVORITOS, {'oferta_ids': [self.oferta1.id, self.oferta2.id, 999999]},
                                      format='json')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(self.ids(), {self.oferta1.id, self.oferta2.id})

    def test_datos_invalidos(self):
        self.iniciar_sesion(self.ana)
        self.assertEqual(self.cliente.post(FAVORITOS, {}, format='json').status_code, 400)
        self.assertEqual(self.cliente.post(FAVORITOS, {'oferta_id': 'abc'}, format='json').status_code, 400)
        self.assertEqual(self.cliente.post(FAVORITOS, {'oferta_ids': list(range(1, 102))}, format='json').status_code, 400)
        self.assertEqual(self.cliente.post(FAVORITOS, {'oferta_id': 999999}, format='json').status_code, 404)

    def test_se_conservan_al_cerrar_sesion(self):
        sesion = self.iniciar_sesion(self.ana)
        self.cliente.post(FAVORITOS, {'oferta_id': self.oferta1.id}, format='json')
        self.assertEqual(self.cliente.post(LOGOUT, {'refresh': sesion['refresh']}, format='json').status_code, 200)
        self.cliente.credentials()
        self.iniciar_sesion(self.ana)
        self.assertEqual(self.ids(), {self.oferta1.id})

    def test_cada_titular_ve_y_quita_solo_los_suyos(self):
        self.iniciar_sesion(self.ana)
        self.cliente.post(FAVORITOS, {'oferta_id': self.oferta1.id}, format='json')
        self.iniciar_sesion(self.beto)
        self.assertEqual(self.ids(), set())
        self.assertEqual(self.cliente.delete(favorito(self.oferta1.id)).status_code, 204)
        self.assertTrue(Favorito.objects.filter(usuario=self.ana, oferta=self.oferta1).exists())

    def test_se_incluyen_en_mis_datos_y_se_borran_con_la_cuenta(self):
        self.iniciar_sesion(self.ana)
        self.cliente.post(FAVORITOS, {'oferta_id': self.oferta2.id}, format='json')
        datos = self.cliente.get(MIS_DATOS)
        self.assertEqual([f['oferta_id'] for f in datos.data['favoritos']], [self.oferta2.id])
        self.assertEqual(self.cliente.delete(CUENTA, {'password': CLAVE}, format='json').status_code, 204)
        self.assertFalse(Favorito.objects.exists())

    def test_oferta_eliminada_por_el_etl_desaparece_de_favoritos(self):
        self.iniciar_sesion(self.ana)
        self.cliente.post(FAVORITOS, {'oferta_ids': [self.oferta1.id, self.oferta2.id]}, format='json')
        self.oferta1.delete()
        self.assertEqual(self.ids(), {self.oferta2.id})

    def test_sin_consentimiento_vigente_no_guarda_pero_puede_ver_y_quitar(self):
        """Ley N.° 21.719: sin aceptar la política vigente no se guardan datos nuevos; sí se ejercen los derechos."""
        Favorito.objects.create(usuario=self.ana, oferta=self.oferta1)
        self.ana.consentimientos.all().delete()
        self.iniciar_sesion(self.ana)
        respuesta = self.cliente.post(FAVORITOS, {'oferta_id': self.oferta2.id}, format='json')
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.data['codigo'], 'consentimiento_requerido')
        self.assertEqual(self.ids(), {self.oferta1.id})
        self.assertEqual(self.cliente.delete(favorito(self.oferta1.id)).status_code, 204)
        self.assertEqual(self.ids(), set())
