"""Aplica la redacción sugerida en el juicio de expertos (dictamen «aplicable con modificaciones»).

Ítems 3, 6, 8, 12, 14, 17, 20, 22, 26, 29, 30, 36 y 38. Se mantienen el número, la dimensión y el área de cada ítem,
así que los resultados guardados siguen siendo comparables por dimensión y por área.
"""
from django.db import migrations

ANTERIORES = {
    3: 'Me atrae la idea de organizar, manejar un presupuesto o vender un producto.',
    6: 'Me gusta conversar con otras personas, escucharlas y entender lo que les pasa.',
    8: 'Me entusiasma la cocina, atender a visitantes o conocer lugares y culturas.',
    12: 'Mantengo la calma y sé cómo ayudar cuando alguien se siente mal o se lastima.',
    14: 'Tengo habilidad manual para usar herramientas o construir objetos.',
    17: 'Tengo paciencia y constancia para cuidar espacios naturales.',
    20: 'Otras personas reconocen que tengo habilidades en algún tema en particular.',
    22: 'Me veo trabajando en un hospital, clínica, centro de salud o en la atención de pacientes.',
    26: 'Me veo trabajando en un colegio, un jardín infantil, un municipio o una organización social.',
    29: 'Al elegir una carrera, considero importante conocer sus oportunidades de empleo y su remuneración.',
    30: 'Al elegir una carrera, considero cuánto dura y cuánto cuesta estudiarla.',
    36: 'Me gustaría apoyar a personas o comunidades que enfrentan dificultades.',
    38: 'Me gustaría que las personas disfruten experiencias agradables gracias a mi trabajo.',
}


def aplicar(apps, schema_editor):
    from Test_Ikigai.preguntas import PREGUNTAS
    pregunta = apps.get_model('Test_Ikigai', 'Pregunta')
    nuevos = {numero: enunciado for numero, _, _, enunciado in PREGUNTAS}
    for numero in ANTERIORES:
        pregunta.objects.filter(numero=numero).update(enunciado=nuevos[numero])


def revertir(apps, schema_editor):
    pregunta = apps.get_model('Test_Ikigai', 'Pregunta')
    for numero, enunciado in ANTERIORES.items():
        pregunta.objects.filter(numero=numero).update(enunciado=enunciado)


class Migration(migrations.Migration):

    dependencies = [
        ('Test_Ikigai', '0003_intentos_del_test'),
    ]

    operations = [
        migrations.RunPython(aplicar, revertir),
    ]
