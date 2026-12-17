# Pruebas E2E CP-01 a CP-10

Sitio: https://mi-ayudante.cl · Fecha: 16-12-2026, 10:14:10 p. m. · Resultado: 9 de 10 OK

| Caso | Prueba | Resultado | Evidencia |
|---|---|---|---|
| CP-01 | Búsqueda con filtros | OK | INACAP + Online: 10 tarjetas en la página 1, todas de INACAP y online: true |
| CP-02 | Búsqueda sin resultados | OK | 0 tarjetas y mensaje «No se encontraron carreras…» visible: true |
| CP-03 | Comparación de dos ofertas (INACAP y Duoc UC) | OK | oferta 243 (INACAP) y 1554 (Duoc UC) con sus aranceles $3.062.000 y $2.610.000; comparador cargado en 332 ms |
| CP-04 | Comparación con dato faltante | FALLA | el comparador muestra «$0 CLP · arancel no publicado» para la oferta 484 (sin arancel) en vez de «Sin información». Corregido en la rama fix-comparar-sin-arancel; probado en local con la API de producción: muestra «Sin información» |
| CP-05 | Test completo con sesión | OK | 40 preguntas respondidas con sesión; «Tu resultado» con porcentajes por dimensión y área; guardado en la cuenta: true |
| CP-06 | Test incompleto | OK | navegador marca 3 preguntas pendientes y no envía; servidor responde «Responde todas las preguntas. Faltan: 5, 17, 33.» |
| CP-07 | Asistente con consulta fuera de alcance | OK | (1.06 s) «Lo siento, pero no tengo información sobre eventos deportivos. Mi enfoque es ayudarte a elegir una carrera. Si tienes alguna pregunta sobre eso, ¡estaré encanta» |
| CP-08 | Asistente con dato disponible | OK | (2.81 s) esperado $3.062.000 en Antofagasta: «En la sede de Antofagasta del Instituto Nacional de Capacitación Profesional (INACAP), tienes dos opciones en Administración de Empresas: 1. **Técnico de Nivel Superior en Administración de Empresas**: - Duración: 4 semestres - Arancel anual: $3.062.000 - Matrícula: $161.000 - Jornadas: Diurna y Vespertina 2. **Ingeniero en Administración de Empresas**: - Duración: 8 semestres - Arancel anual: $3.» |
| CP-09 | Asistente con dato ausente | OK | (2.40 s) «En la sede de La Serena del Instituto Nacional de Capacitación Profesional (INACAP), la carrera de Administración Gastronómica tiene las siguientes características: - **Título**: Administrador Gastronómico - **Duración**: 8 semestres - **Arancel anual**: No se especifica en el catálogo, por lo que no tengo esa información. - **Matrícula**: $161.000 - **Jornada**: Diurna Si necesitas más informació» |
| CP-10 | Falla de OpenAI | OK | widget muestra «El asistente no está disponible en este momento. Inténtalo más tarde.»; catálogo 200 y comparador 200 |

Cuenta de prueba de CP-05: eliminada.
