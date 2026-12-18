"""API REST del catálogo para la capa BFF en PHP: filtra y pagina en el servidor."""
from django.db.models import CharField, Func, Q, Value
from django.db.models.functions import Lower
from django.db.models.lookups import Contains
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from scraper.catalogos import AREAS_ESTUDIO, normalizar_texto
from scraper.documentacion import FILTROS_CATALOGO, FiltrosSerializer
from scraper.models import Institucion, Jornada, OfertaAcademica, Sede
from scraper.serializers import OfertaSerializer

MAXIMO_IDS = 50

# Letras con tilde (y la ñ) y sus equivalentes sin tilde, para que «informatica» encuentre «Informática»
# y «diseno» encuentre «Diseño»
_CON_TILDE = 'áéíóúàèìòùäëïöüâêîôûãõçñ'
_SIN_TILDE = 'aeiouaeiouaeiouaeiouaocn'


def sin_tildes(campo):
    """Expresión SQL con el campo en minúsculas y sin tildes (translate de PostgreSQL, sin extensiones)."""
    return Func(Lower(campo), Value(_CON_TILDE), Value(_SIN_TILDE), function='translate', output_field=CharField())


def quitar_tildes(texto):
    """Lo mismo que sin_tildes, pero para el texto que escribe el usuario."""
    return texto.lower().translate(str.maketrans(_CON_TILDE, _SIN_TILDE))


# Los listados van en orden alfabético por carrera, sin poner una institución antes que otra: así ninguna
# aparece primero por defecto y el catálogo no inclina la elección. A igual nombre, desempata el código.
ORDEN_CARRERA = sin_tildes('carrera__nombre_carrera')


def clave_sede(nombre):
    """Identificador de sede para URLs y selects, por ejemplo 'san_joaquin'."""
    return normalizar_texto(nombre).replace(' ', '_')


class PaginacionCatalogo(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class OfertasBaseView:
    permission_classes = [AllowAny]
    serializer_class = OfertaSerializer
    queryset = OfertaAcademica.objects.select_related('institucion', 'carrera', 'sede', 'jornada').prefetch_related(
        'carrera__menciones'
    ).order_by(
        ORDEN_CARRERA, 'institucion__codigo', 'carrera__nombre_carrera', 'sede__nombre_sede',
        'jornada__tipo_jornada', 'id',
    )


@extend_schema_view(get=extend_schema(tags=['Catálogo'], summary='Ofertas académicas (carrera + sede + jornada)',
                                      parameters=FILTROS_CATALOGO))
class OfertaListView(OfertasBaseView, ListAPIView):
    """
    Filtros: q, institucion, sede, modalidad, region, nivel, area (clave del test Ikigai, una o varias separadas
    por coma), carrera (contiene), excluir (no contiene),
    carrera_id (todas las ofertas de una carrera)
    e ids (lista separada por comas, para comparar o mostrar guardados).
    """
    pagination_class = PaginacionCatalogo

    def get_queryset(self):
        consulta = super().get_queryset()
        parametros = self.request.query_params

        if ids := parametros.get('ids'):
            numeros = [int(valor) for valor in ids.split(',') if valor.strip().isdigit()][:MAXIMO_IDS]
            consulta = consulta.filter(id__in=numeros)
        if (carrera_id := parametros.get('carrera_id', '')).isdigit():
            consulta = consulta.filter(carrera_id=int(carrera_id))
        if texto := parametros.get('q', '').strip():
            buscado = quitar_tildes(texto)
            consulta = consulta.filter(
                Q(Contains(sin_tildes('carrera__nombre_carrera'), buscado))
                | Q(Contains(sin_tildes('institucion__nombre'), buscado))
                | Q(institucion__codigo__iexact=texto)
            )
        if institucion := parametros.get('institucion'):
            consulta = consulta.filter(institucion__codigo__iexact=institucion)
        if sede := parametros.get('sede'):
            buscada = clave_sede(sede)
            ids_sede = [id_sede for id_sede, nombre in Sede.objects.filter(ofertaacademica__isnull=False)
                        .values_list('id', 'nombre_sede').distinct() if clave_sede(nombre) == buscada]
            consulta = consulta.filter(sede_id__in=ids_sede)
        if modalidad := parametros.get('modalidad'):
            consulta = consulta.filter(jornada__modalidad__iexact=modalidad)
        if region := parametros.get('region'):
            consulta = consulta.filter(sede__region__iexact=region)
        if nivel := parametros.get('nivel'):
            consulta = consulta.filter(carrera__nivel_formacion__iexact=nivel)
        if area := parametros.get('area', '').strip():
            claves = [clave.strip().lower() for clave in area.split(',') if clave.strip()]
            consulta = consulta.filter(carrera__area_estudio__in=claves)
        if carrera := parametros.get('carrera', '').strip():
            consulta = consulta.filter(carrera__nombre_carrera__icontains=carrera)
        if excluir := parametros.get('excluir', '').strip():
            consulta = consulta.exclude(carrera__nombre_carrera__icontains=excluir)
        return consulta


@extend_schema_view(get=extend_schema(tags=['Catálogo'], summary='Detalle de una oferta académica'))
class OfertaDetailView(OfertasBaseView, RetrieveAPIView):
    pass


class FiltrosView(APIView):
    """Opciones reales para los selects del buscador."""
    permission_classes = [AllowAny]

    @extend_schema(tags=['Catálogo'], summary='Opciones de los filtros del buscador', responses=FiltrosSerializer)
    def get(self, request):
        # Una consulta por filtro (6 en total): solo las columnas necesarias, sin cargar objetos completos
        sedes = {}
        for nombre in (Sede.objects.filter(ofertaacademica__isnull=False)
                       .values_list('nombre_sede', flat=True).distinct().order_by('nombre_sede')):
            sedes.setdefault(clave_sede(nombre), nombre)
        areas_con_oferta = set(OfertaAcademica.objects.values_list('carrera__area_estudio', flat=True).distinct())

        def distintos(consulta, campo):
            return sorted(valor for valor in consulta.values_list(campo, flat=True).distinct() if valor)

        return Response({
            'instituciones': [
                {'clave': i.codigo.lower(), 'nombre': i.nombre}
                for i in Institucion.objects.filter(ofertaacademica__isnull=False).distinct().order_by('codigo')
            ],
            'sedes': [{'clave': clave, 'nombre': nombre} for clave, nombre in sedes.items()],
            'modalidades': distintos(Jornada.objects.filter(ofertaacademica__isnull=False), 'modalidad'),
            'regiones': distintos(Sede.objects.filter(ofertaacademica__isnull=False), 'region'),
            'niveles': distintos(OfertaAcademica.objects.all(), 'carrera__nivel_formacion'),
            'areas': [
                {'clave': clave, 'nombre': AREAS_ESTUDIO[clave]}
                for clave in AREAS_ESTUDIO
                if clave in areas_con_oferta
            ],
        })
