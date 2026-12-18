"""Catálogo agrupado por carrera: una tarjeta por carrera, sin repetirla por cada sede o jornada."""
from django.db.models import Count, Max, Min, Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from scraper.api import OfertaListView, PaginacionCatalogo, sin_tildes
from scraper.api_mallas import mallas_digitales, ruta_malla_pdf, ruta_malla_pdf_mencion
from scraper.catalogos import AREAS_ESTUDIO
from scraper.documentacion import FILTROS_CATALOGO, CarreraDetalleSerializer, CarreraPaginadaSerializer
from scraper.models import Carrera
from scraper.serializers import OfertaSerializer


def ofertas_filtradas(request):
    """Reutiliza los mismos filtros de /api/v1/ofertas/ (q, institucion, region, modalidad, ...)."""
    vista = OfertaListView()
    vista.request = request
    vista.kwargs = {}
    return vista.get_queryset()


def arancel_desde(resumen):
    """Arancel más bajo de la carrera, anual si existe para comparar entre instituciones.

    'calculado' indica que el monto se derivó de la cuota mensual publicada (valor referencial).
    """
    for periodo in ('anual', 'semestral', 'mensual'):
        monto = resumen.get(f'min_{periodo}')
        if monto is not None:
            calculado = bool(resumen.get('total_calculados')) and periodo != 'mensual'
            return {'monto': int(monto), 'periodo': periodo, 'calculado': calculado}
    return None


def duracion_carrera(carrera, resumen):
    """Duración publicada y rango en meses (puede variar por modalidad: presencial u online)."""
    semestres = carrera.duracion_semestres
    minimo, maximo = resumen.get('min_meses'), resumen.get('max_meses')
    if minimo is None and semestres:
        minimo = maximo = semestres * 6
    texto = carrera.duracion_texto or (f'{semestres} semestres' if semestres else '')
    return texto, {'min': minimo, 'max': maximo} if minimo is not None else None


def datos_carrera(carrera, resumen, detalle):
    duracion_texto, duracion_meses = duracion_carrera(carrera, resumen)
    return {
        'id': carrera.id,
        'carrera': carrera.nombre_carrera,
        'institucion': carrera.institucion.nombre if carrera.institucion else '',
        'institucion_codigo': carrera.institucion.codigo if carrera.institucion else '',
        'nivel': carrera.nivel_formacion,
        'titulo': carrera.titulo_otorgado,
        'duracion_semestres': carrera.duracion_semestres,
        'duracion_texto': duracion_texto,
        'duracion_meses': duracion_meses,
        # Malla digital en el sitio de la institución y descarga en PDF (ruta relativa de esta API)
        'malla_url': carrera.url_malla,
        'malla_pdf_url': ruta_malla_pdf(carrera),
        'mallas_digitales': mallas_digitales(carrera),
        'url_carrera': carrera.url_carrera or None,
        'area_estudio': carrera.area_estudio,
        'area_estudio_nombre': AREAS_ESTUDIO.get(carrera.area_estudio, ''),
        'area_institucion': carrera.area_institucion,
        # Nombre sin la mención: agrupa las carreras que se publican una por mención
        'nombre_base': carrera.nombre_base or carrera.nombre_carrera,
        'menciones': [
            {
                'id': m.id,
                'nombre': m.nombre,
                'competencias': [c for c in m.competencias.splitlines() if c],
                'malla_url': m.url_malla,
                'malla_pdf_url': ruta_malla_pdf_mencion(m),
            }
            for m in carrera.menciones.all()
        ],
        'total_ofertas': resumen.get('total_ofertas', 0),
        'total_sedes': resumen.get('total_sedes', 0),
        'sedes': sorted(detalle['sedes']),
        'regiones': sorted(detalle['regiones']),
        'modalidades': sorted(detalle['modalidades']),
        'arancel_desde': arancel_desde(resumen),
    }


def resumir(ofertas, ids_carrera):
    """Cuenta ofertas y sedes, y junta sedes, regiones y modalidades de cada carrera."""
    ofertas = ofertas.filter(carrera_id__in=ids_carrera).order_by()
    resumenes = {
        fila['carrera_id']: fila
        for fila in ofertas.values('carrera_id').annotate(
            total_ofertas=Count('id'),
            total_sedes=Count('sede', distinct=True),
            min_anual=Min('arancel_anual_clp'),
            min_semestral=Min('arancel_semestral_clp'),
            min_mensual=Min('arancel_mensual_clp'),
            total_calculados=Count('id', filter=Q(aranceles_calculados=True)),
            min_meses=Min('duracion_meses'),
            max_meses=Max('duracion_meses'),
        )
    }
    detalles = {i: {'sedes': set(), 'regiones': set(), 'modalidades': set()} for i in ids_carrera}
    for carrera_id, sede, region, modalidad in ofertas.values_list(
        'carrera_id', 'sede__nombre_sede', 'sede__region', 'jornada__modalidad'
    ).distinct():
        detalle = detalles[carrera_id]
        detalle['sedes'].add(sede)
        if region:
            detalle['regiones'].add(region)
        if modalidad:
            detalle['modalidades'].add(modalidad)
    return resumenes, detalles


class CarreraListView(APIView):
    """GET /api/v1/carreras/: mismos filtros que /api/v1/ofertas/, pero una fila por carrera."""
    permission_classes = [AllowAny]

    @extend_schema(tags=['Catálogo'], summary='Carreras agrupadas (una fila por carrera)', operation_id='carreras_listar',
                   parameters=FILTROS_CATALOGO, responses=CarreraPaginadaSerializer)
    def get(self, request):
        ofertas = ofertas_filtradas(request)
        carreras = (
            Carrera.objects.filter(id__in=ofertas.order_by().values('carrera_id'))
            .select_related('institucion')
            .prefetch_related('menciones')
            # Orden alfabético por carrera, sin poner una institución primero (ver ORDEN_CARRERA en api.py)
            .order_by(sin_tildes('nombre_carrera'), 'institucion__codigo', 'nombre_carrera', 'id')
        )
        paginador = PaginacionCatalogo()
        pagina = paginador.paginate_queryset(carreras, request, view=self)
        ids = [carrera.id for carrera in pagina]
        resumenes, detalles = resumir(ofertas, ids)
        return paginador.get_paginated_response(
            [datos_carrera(c, resumenes.get(c.id, {}), detalles[c.id]) for c in pagina]
        )


class CarreraDetailView(APIView):
    """GET /api/v1/carreras/<id>/: la carrera con todas sus ofertas (sedes, jornadas y aranceles)."""
    permission_classes = [AllowAny]

    @extend_schema(tags=['Catálogo'], summary='Detalle de una carrera con todas sus ofertas',
                   responses=CarreraDetalleSerializer)
    def get(self, request, pk):
        carrera = get_object_or_404(Carrera.objects.select_related('institucion').prefetch_related('menciones'), pk=pk)
        ofertas = OfertaListView.queryset.filter(carrera=carrera)
        resumenes, detalles = resumir(ofertas, [carrera.id])
        datos = datos_carrera(carrera, resumenes.get(carrera.id, {}), detalles[carrera.id])
        datos['ofertas'] = OfertaSerializer(ofertas, many=True).data
        return Response(datos)
