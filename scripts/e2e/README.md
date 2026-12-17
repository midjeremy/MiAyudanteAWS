# Casos de prueba CP-01 a CP-14 (ID 47)

Cada caso del Informe 2 se ejecuta con alguna de estas herramientas:

| Casos | Cómo se ejecuta | Dónde queda la evidencia |
|---|---|---|
| CP-01 a CP-10 | `node scripts/e2e/casos_prueba.js https://mi-ayudante.cl resultados.md` (Playwright contra el sitio publicado) | `resultados_<fecha>.md` en esta carpeta |
| CP-11 | Prueba automática `scraper.test_casos_prueba.Cp11CargaFallidaTests` (CI): un lote con la estructura HTML de Duoc UC alterada queda en ERROR con el motivo y el catálogo vigente no cambia | Ejecución del CI en cada PR |
| CP-12 | Cada lote completo registra N_ref (índice del portal), carreras cargadas, cobertura y faltantes. `python manage.py reporte_kpi01 --faltantes` en la EC2 | Admin de Django → Lotes del ETL, y la salida del reporte |
| CP-13 | `bash infraestructura_aws/servidor/simulacro_cp13.sh` en AWS CloudShell (restaura RDS y EC2 en paralelo sin tocar producción, cronometra y borra lo creado) | Salida del script (RTO y RPO medidos) |
| CP-14 | Red: el grupo de seguridad de RDS solo acepta 5432 desde el de la EC2 y la base no es pública (`main.tf`); se comprueba desde fuera con `Test-NetConnection 13.216.6.45 -Port 5432` (PowerShell). Privacidad: `scraper.test_casos_prueba.Cp14PrivacidadAsistenteTests` verifica que una consulta con un correo no agrega filas a ninguna tabla | Captura de Test-NetConnection y ejecución del CI |

## Notas de `casos_prueba.js`

- Necesita Playwright con Chromium: `npm i playwright && npx playwright install chromium`.
- CP-01 usa los filtros que tiene la interfaz (institución y modalidad). El Informe 2 pedía «INACAP + jornada vespertina»: la jornada se muestra en cada tarjeta, pero no es un filtro de la página.
- CP-05 crea una cuenta `e2e-<fecha>@mi-ayudante.cl`, responde el test con sesión y al final la elimina desde Perfil (supresión de la Ley 21.719): no deja datos en producción.
- CP-07 a CP-09 hacen 3 consultas reales al asistente (consumen la cuenta de OpenAI) y anotan el tiempo de respuesta.
- CP-10 simula la caída de OpenAI respondiendo 502 en el puente `chat.php` desde el navegador; la respuesta 500 de Django ante la falla real la cubre `chatbot.tests.ChatbotApiTests.test_error_interno_no_expone_detalles`.
- El script termina con código 1 si algún caso falla.
