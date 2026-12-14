"""Cálculo del Test Ikigai con la escala Likert de 1 a 5.

Según el documento de validación, el sistema calcula un puntaje por dimensión y por
área y lo expresa como porcentaje de 0 % a 100 %: el promedio de las respuestas se
lleva a ese rango, de modo que 1 (muy en desacuerdo) = 0 % y 5 (muy de acuerdo) = 100 %.
"""
from itertools import groupby

from .preguntas import AREAS, DIMENSIONES, GENERAL, VALOR_MAXIMO, VALOR_MINIMO


class RespuestasInvalidas(ValueError):
    """Las respuestas no cubren exactamente las preguntas o traen valores fuera de la escala."""


def porcentaje_likert(puntajes):
    """Promedio de respuestas 1-5 convertido a porcentaje 0-100, con dos decimales."""
    if not puntajes:
        return 0.0
    promedio = sum(puntajes) / len(puntajes)
    return round((promedio - VALOR_MINIMO) / (VALOR_MAXIMO - VALOR_MINIMO) * 100, 2)


def _valor_likert(valor):
    # bool es subclase de int: True no debe contar como 1
    if isinstance(valor, bool):
        return None
    if isinstance(valor, str) and valor.strip().isdigit():
        valor = int(valor.strip())
    if isinstance(valor, int) and VALOR_MINIMO <= valor <= VALOR_MAXIMO:
        return valor
    return None


def normalizar_respuestas(respuestas, numeros_validos):
    """Valida {"numero": valor} y devuelve {numero(int): valor(int)}.

    Exige una respuesta por cada pregunta (todas son obligatorias) y ninguna extra.
    """
    if not isinstance(respuestas, dict) or not respuestas:
        raise RespuestasInvalidas('Envía las respuestas como un objeto {"número de pregunta": valor}.')

    limpias = {}
    for clave, valor in respuestas.items():
        try:
            numero = int(clave)
        except (TypeError, ValueError):
            raise RespuestasInvalidas(f'"{clave}" no es un número de pregunta.')
        if numero not in numeros_validos:
            raise RespuestasInvalidas(f'La pregunta {numero} no existe.')
        valor_ok = _valor_likert(valor)
        if valor_ok is None:
            raise RespuestasInvalidas(
                f'La respuesta a la pregunta {numero} debe ser un número entero de {VALOR_MINIMO} a {VALOR_MAXIMO}.'
            )
        limpias[numero] = valor_ok

    faltantes = sorted(set(numeros_validos) - set(limpias))
    if faltantes:
        raise RespuestasInvalidas('Faltan respuestas para las preguntas: ' + ', '.join(map(str, faltantes)) + '.')
    return limpias


def calcular_resultado(respuestas, preguntas):
    """Calcula el porcentaje por dimensión y por área.

    respuestas: {numero: valor 1-5}, ya validadas.
    preguntas: iterable de objetos o tuplas con numero, dimension y area.
    """
    por_dimension = {clave: [] for clave, _, _ in DIMENSIONES}
    por_area = {clave: [] for clave, _, _ in AREAS if clave != GENERAL}

    for pregunta in preguntas:
        valor = respuestas.get(pregunta.numero)
        if valor is None:
            continue
        por_dimension[pregunta.dimension].append(valor)
        # Los ítems generales miden la intensidad de la dimensión, no un área
        if pregunta.area != GENERAL:
            por_area[pregunta.area].append(valor)

    dimensiones = {clave: porcentaje_likert(valores) for clave, valores in por_dimension.items()}
    areas = {clave: porcentaje_likert(valores) for clave, valores in por_area.items()}
    return {'dimensiones': dimensiones, 'areas': areas}


def desempate_por_area(respuestas, preguntas, dimensiones):
    """Promedio de las respuestas de cada área, dando más peso a las dimensiones más altas de la persona.

    Solo sirve para ordenar áreas con el mismo puntaje (ver repartir_areas): entre dos áreas iguales queda
    primero la que marcó más alto en las dimensiones que más la representan.
    """
    suma = {}
    for pregunta in preguntas:
        valor = respuestas.get(pregunta.numero)
        if valor is not None and pregunta.area != GENERAL:
            peso = float(dimensiones[pregunta.dimension])
            suma[pregunta.area] = suma.get(pregunta.area, 0) + peso * (valor - VALOR_MINIMO)
    return {area: round(total, 4) for area, total in suma.items()}


def repartir_areas(puntajes_area, desempate=None):
    """Reparte el 100 % entre las áreas según su puntaje, con un decimal y sumando exactamente 100.

    Dos áreas con el mismo puntaje se separan con el desempate, en menos de lo que vale un paso de la escala:
    nunca pasan a un área de puntaje mayor. Si también empatan ahí, la persona respondió lo mismo en ambas y
    comparten el porcentaje. Sin ninguna coincidencia (todo en 1) no hay qué repartir y quedan en 0.
    """
    desempate = desempate or {}
    # Un paso de la escala en una de las 4 preguntas del área mueve su puntaje en 6,25: el ajuste queda por debajo
    ajuste_maximo = 5
    afinidad = {}
    claves = sorted(puntajes_area, key=lambda c: puntajes_area[c])
    for puntaje, grupo in groupby(claves, key=lambda c: puntajes_area[c]):
        grupo = list(grupo)
        niveles = sorted({desempate.get(c, 0) for c in grupo})
        for c in grupo:
            afinidad[c] = puntaje + ajuste_maximo * niveles.index(desempate.get(c, 0)) / len(niveles)

    total = sum(afinidad.values())
    if not total:
        return {c: 0.0 for c in puntajes_area}
    # Se reparte en décimas; las que sobran al redondear van a las áreas con mayor resto
    exactas = {c: valor * 1000 / total for c, valor in afinidad.items()}
    decimas = {c: int(valor) for c, valor in exactas.items()}
    faltan = 1000 - sum(decimas.values())
    for c in sorted(exactas, key=lambda c: -(exactas[c] - decimas[c]))[:faltan]:
        decimas[c] += 1
    return {c: valor / 10 for c, valor in decimas.items()}


def areas_ordenadas(puntajes_area, desempate=None):
    """Lista de áreas de mayor a menor coincidencia; en empate, el orden del documento.

    porcentaje: puntaje propio del área (0 a 100), como en el documento de validación.
    reparto: parte del 100 % que le toca entre todas las áreas; es lo que ve el estudiante.
    """
    orden = {clave: i for i, (clave, _, _) in enumerate(AREAS)}
    info = {clave: (nombre, ejemplos) for clave, nombre, ejemplos in AREAS}
    puntajes = {c: valor for c, valor in puntajes_area.items() if c in info}
    desempate = desempate or {}
    reparto = repartir_areas(puntajes, desempate)
    claves = sorted(puntajes, key=lambda c: (-puntajes[c], -desempate.get(c, 0), orden[c]))
    return [
        {'clave': c, 'nombre': info[c][0], 'ejemplos': info[c][1], 'porcentaje': puntajes[c], 'reparto': reparto[c]}
        for c in claves
    ]
