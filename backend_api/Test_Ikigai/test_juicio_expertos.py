"""Verificación de las observaciones del juicio de expertos incorporadas al cuestionario (dictamen «aplicable con
modificaciones», 11/11/2026). Cada caso corresponde a una fila de la matriz observación → cambio → verificación."""
from collections import Counter

from django.test import TestCase

from Test_Ikigai.models import Pregunta
from Test_Ikigai.preguntas import ESCALA

REDACCION_DE_LA_EXPERTA = {
    3: 'Me interesa organizar recursos, planificar un presupuesto o desarrollar actividades de comercialización.',
    6: 'Me interesa escuchar a otras personas, comprender sus experiencias y participar en actividades de apoyo o aprendizaje.',
    8: 'Me interesa conocer lugares y culturas, participar en experiencias turísticas o realizar actividades relacionadas con la gastronomía.',
    12: 'Me considero capaz de mantener la calma y buscar ayuda adecuada cuando una persona se siente mal o se lastima.',
    14: 'Tengo facilidad o interés por aprender tareas prácticas, utilizar herramientas y construir o reparar objetos.',
    17: 'Tengo disposición y constancia para realizar actividades de cuidado del entorno natural y los seres vivos.',
    20: 'Otras personas suelen reconocer en mí habilidades o fortalezas en determinadas actividades o materias.',
    22: 'Me veo trabajando en espacios relacionados con la salud, realizando tareas de atención, prevención, apoyo o análisis.',
    26: 'Me veo trabajando en espacios educativos, comunitarios o institucionales, realizando actividades de formación, orientación o apoyo a personas.',
    29: 'Al elegir una carrera, considero importante conocer sus oportunidades de empleo.',
    30: 'Al elegir una carrera, considero importante conocer su duración y las alternativas de financiamiento disponibles.',
    36: 'Me gustaría contribuir al bienestar y desarrollo de las personas y comunidades mediante acciones educativas, sociales o comunitarias.',
    38: 'Me gustaría contribuir a que las personas conozcan lugares, culturas y experiencias gastronómicas o turísticas enriquecedoras.',
}


class JuicioExpertosTests(TestCase):
    def test_redaccion_sugerida_aplicada(self):
        for numero, texto in REDACCION_DE_LA_EXPERTA.items():
            self.assertEqual(Pregunta.objects.get(numero=numero).enunciado, texto, numero)

    def test_items_29_y_30_ya_no_mezclan_variables(self):
        """La experta pidió no condicionar la elección a la remuneración ni a la situación económica familiar."""
        self.assertNotIn('remuneración', Pregunta.objects.get(numero=29).enunciado)
        self.assertNotIn('cuesta', Pregunta.objects.get(numero=30).enunciado)

    def test_se_mantiene_la_estructura_validada(self):
        """«No se requiere agregar ni eliminar ítems»: 40 ítems, 10 por dimensión, mismas áreas."""
        self.assertEqual(Pregunta.objects.count(), 40)
        self.assertEqual(set(Counter(Pregunta.objects.values_list('dimension', flat=True)).values()), {10})

    def test_la_escala_describe_cada_alternativa(self):
        self.assertEqual([v for v, _ in ESCALA], [1, 2, 3, 4, 5])
        self.assertTrue(all(etiqueta for _, etiqueta in ESCALA))
