"""Contenido del Test Vocacional Ikigai.

Fuente: "Matriz de Validación por Juicio de Expertos – Test Ikigai" (Proyecto de Título
Mi Ayudante, INACAP). Dictamen de la experta (Trabajo Social, 11/11/2026): «aplicable con
modificaciones». Los 40 ítems, sus dimensiones, sus áreas y la escala Likert vienen de la matriz;
en los ítems 3, 6, 8, 12, 14, 17, 20, 22, 26, 29, 30, 36 y 38 se aplicó la redacción que la
experta sugirió (migración 0004). La correspondencia observación → cambio → verificación está en
la matriz de observaciones del Informe 2. Para cambiar un enunciado, edítelo en esta lista y
ejecute `python manage.py cargar_preguntas_ikigai` (o agregue una migración de datos).
"""

# Escala de respuesta que ve el estudiante (sección II del documento)
ESCALA = [
    (1, 'Muy en desacuerdo'),
    (2, 'En desacuerdo'),
    (3, 'Ni de acuerdo ni en desacuerdo'),
    (4, 'De acuerdo'),
    (5, 'Muy de acuerdo'),
]
VALOR_MINIMO = ESCALA[0][0]
VALOR_MAXIMO = ESCALA[-1][0]

# Dimensiones del test: clave, nombre y qué explora
DIMENSIONES = [
    ('pasion', 'Pasión', 'Lo que me gusta: actividades y temas que disfruto.'),
    ('vocacion', 'Vocación', 'En lo que soy bueno/a: habilidades en las que me destaco.'),
    ('profesion', 'Profesión', 'Dónde me veo trabajando y lo que me puede dar sustento.'),
    ('mision', 'Misión', 'Lo que la sociedad necesita: cómo me gustaría aportar a las personas y a la sociedad.'),
]

# Áreas de carreras (cada área tiene un ítem en cada dimensión). "general" mide la
# intensidad de la dimensión sin apuntar a un área, así que no se usa para sugerir áreas.
GENERAL = 'general'
AREAS = [
    ('tecnologia', 'Tecnología', 'Informática, programación, redes, ciberseguridad'),
    ('salud', 'Salud', 'Enfermería, laboratorio clínico, odontología, preparación física'),
    ('economia', 'Economía y Administración', 'Administración, contabilidad, comercio, logística'),
    ('industria', 'Industria y construcción', 'Mecánica, electricidad, construcción, minería'),
    ('arte', 'Arte y comunicación', 'Diseño gráfico, publicidad, audiovisual, música'),
    ('educacion', 'Educación y social', 'Educación de párvulos, trabajo social, asistente social'),
    ('naturaleza', 'Naturaleza y medio ambiente', 'Agronomía, veterinaria, acuicultura, gestión ambiental'),
    ('turismo', 'Turismo y gastronomía', 'Gastronomía, hotelería, turismo, eventos'),
    (GENERAL, 'General', 'Mide la intensidad de cada dimensión sin apuntar a un área'),
]

# (número, dimensión, área, enunciado)
PREGUNTAS = [
    # Dimensión Pasión (Lo que me gusta)
    (1, 'pasion', 'tecnologia', 'Me entretiene aprender cómo funcionan los computadores, las aplicaciones o internet.'),
    (2, 'pasion', 'salud', 'Me interesan los temas relacionados con el cuerpo humano y el cuidado de la salud.'),
    (3, 'pasion', 'economia', 'Me interesa organizar recursos, planificar un presupuesto o desarrollar actividades de comercialización.'),
    (4, 'pasion', 'industria', 'Disfruto armar, reparar o entender cómo funcionan máquinas, motores o instalaciones.'),
    (5, 'pasion', 'arte', 'Disfruto crear cosas visuales o audiovisuales, como dibujos, diseños, fotos, videos o música.'),
    (6, 'pasion', 'educacion', 'Me interesa escuchar a otras personas, comprender sus experiencias y participar en actividades de apoyo o aprendizaje.'),
    (7, 'pasion', 'naturaleza', 'Disfruto estar en contacto con la naturaleza, los animales o los cultivos.'),
    (8, 'pasion', 'turismo', 'Me interesa conocer lugares y culturas, participar en experiencias turísticas o realizar actividades relacionadas con la gastronomía.'),
    (9, 'pasion', GENERAL, 'Hay actividades que disfruto tanto que pierdo la noción del tiempo cuando las hago.'),
    (10, 'pasion', GENERAL, 'En mi tiempo libre aprendo por mi cuenta sobre temas que me interesan.'),
    # Dimensión Vocación (En lo que soy bueno/a)
    (11, 'vocacion', 'tecnologia', 'Aprendo con facilidad a usar programas, aplicaciones o dispositivos nuevos.'),
    (12, 'vocacion', 'salud', 'Me considero capaz de mantener la calma y buscar ayuda adecuada cuando una persona se siente mal o se lastima.'),
    (13, 'vocacion', 'economia', 'Se me dan bien los cálculos, ordenar información y llevar cuentas.'),
    (14, 'vocacion', 'industria', 'Tengo facilidad o interés por aprender tareas prácticas, utilizar herramientas y construir o reparar objetos.'),
    (15, 'vocacion', 'arte', 'Se me da bien expresar ideas de forma creativa.'),
    (16, 'vocacion', 'educacion', 'Me resulta fácil explicar cosas a otras personas o ayudarlas a aprender.'),
    (17, 'vocacion', 'naturaleza', 'Tengo disposición y constancia para realizar actividades de cuidado del entorno natural y los seres vivos.'),
    (18, 'vocacion', 'turismo', 'Me desenvuelvo bien atendiendo a personas que no conozco.'),
    (19, 'vocacion', GENERAL, 'Cuando una tarea me resulta difícil, persisto hasta hacerla bien.'),
    (20, 'vocacion', GENERAL, 'Otras personas suelen reconocer en mí habilidades o fortalezas en determinadas actividades o materias.'),
    # Dimensión Profesión (Dónde me veo trabajando y lo que me puede dar sustento)
    (21, 'profesion', 'tecnologia', 'Me veo trabajando frente a un computador, desarrollando o administrando sistemas.'),
    (22, 'profesion', 'salud', 'Me veo trabajando en espacios relacionados con la salud, realizando tareas de atención, prevención, apoyo o análisis.'),
    (23, 'profesion', 'economia', 'Me veo trabajando en una oficina, una empresa o un emprendimiento propio.'),
    (24, 'profesion', 'industria', 'Me veo trabajando en terreno: en una obra, un taller, una planta o una faena.'),
    (25, 'profesion', 'arte', 'Me veo trabajando en una agencia, un estudio, un medio de comunicación o creando contenidos.'),
    (26, 'profesion', 'educacion', 'Me veo trabajando en espacios educativos, comunitarios o institucionales, realizando actividades de formación, orientación o apoyo a personas.'),
    (27, 'profesion', 'naturaleza', 'Me veo trabajando al aire libre: en el campo, el mar, un vivero o un área protegida.'),
    (28, 'profesion', 'turismo', 'Me veo trabajando en un hotel, un restaurante, una agencia de viajes o en la organización de eventos.'),
    (29, 'profesion', GENERAL, 'Al elegir una carrera, considero importante conocer sus oportunidades de empleo.'),
    (30, 'profesion', GENERAL, 'Al elegir una carrera, considero importante conocer su duración y las alternativas de financiamiento disponibles.'),
    # Dimensión Misión (Lo que la sociedad necesita)
    (31, 'mision', 'tecnologia', 'Me gustaría usar la tecnología para resolver problemas de las personas.'),
    (32, 'mision', 'salud', 'Me gustaría contribuir a que las personas tengan mejor salud y bienestar.'),
    (33, 'mision', 'economia', 'Me gustaría ayudar a que empresas o emprendimientos crezcan y generen empleo.'),
    (34, 'mision', 'industria', 'Me gustaría contribuir a construir o mantener obras que la gente necesita, como viviendas, caminos o redes de energía.'),
    (35, 'mision', 'arte', 'Me gustaría comunicar ideas o mensajes que influyan positivamente en otras personas.'),
    (36, 'mision', 'educacion', 'Me gustaría contribuir al bienestar y desarrollo de las personas y comunidades mediante acciones educativas, sociales o comunitarias.'),
    (37, 'mision', 'naturaleza', 'Me gustaría contribuir al cuidado del medio ambiente y de los recursos naturales.'),
    (38, 'mision', 'turismo', 'Me gustaría contribuir a que las personas conozcan lugares, culturas y experiencias gastronómicas o turísticas enriquecedoras.'),
    (39, 'mision', GENERAL, 'Me motiva que mi trabajo futuro tenga un impacto positivo en mi comunidad.'),
    (40, 'mision', GENERAL, 'Considero importante que mi carrera responda a necesidades reales de la sociedad.'),
]


def cargar_preguntas(modelo_pregunta):
    """Crea o actualiza las 40 preguntas usando el número como clave.

    Recibe el modelo como parámetro para poder usarse desde una migración
    (apps.get_model) y desde el comando de gestión.
    """
    for numero, dimension, area, enunciado in PREGUNTAS:
        modelo_pregunta.objects.update_or_create(
            numero=numero,
            defaults={'dimension': dimension, 'area': area, 'enunciado': enunciado},
        )
    return len(PREGUNTAS)
