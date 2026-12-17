// Pruebas E2E de los casos CP-01 a CP-10 contra el sitio publicado (ID 47).
// Uso:  node scripts/e2e/casos_prueba.js [URL_BASE] [archivo_resultado.md]
//       URL_BASE por defecto: https://mi-ayudante.cl
// Necesita Playwright con Chromium (npm i playwright && npx playwright install chromium).
//
// CP-05 crea una cuenta de prueba (e2e-<fecha>@mi-ayudante.cl), responde el test con sesión y al final borra la
// cuenta desde Perfil (supresión de la Ley 21.719), así que no deja datos en producción.
// El asistente (CP-07 a CP-09) consume la cuenta de OpenAI: son 3 consultas por ejecución.
// CP-11 a CP-14 no se prueban desde el navegador: ver scripts/e2e/README.md.
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const BASE = (process.argv[2] || 'https://mi-ayudante.cl').replace(/\/$/, '');
// El informe se escribe siempre en la carpeta actual: solo se toma el nombre del archivo, no una ruta
const SALIDA = path.join(process.cwd(), path.basename(process.argv[3] || 'resultados_e2e.md'));
const T = `${BASE}/templates`;
const OFERTA_SIN_ARANCEL = 484;  // INACAP · Administración Gastronómica · La Serena · Diurna (sin arancel publicado)

const resultados = [];
function registrar(cp, nombre, ok, evidencia) {
  resultados.push({ cp, nombre, ok, evidencia });
  console.log(`${ok ? 'OK   ' : 'FALLA'} ${cp} ${nombre}: ${evidencia}`);
}
async function caso(cp, nombre, fn) {
  try {
    const [ok, evidencia] = await fn();
    registrar(cp, nombre, ok, evidencia);
  } catch (e) {
    registrar(cp, nombre, false, `Error: ${e.message.split('\n')[0]}`);
  }
}
const clp = n => '$' + Math.round(Number(n)).toLocaleString('es-CL').replaceAll(',', '.');

async function ofertas(pagina, params) {
  const r = await pagina.request.get(`${BASE}/api/v1/ofertas/?page_size=200&${params}`);
  return (await r.json()).results;
}

async function preguntarAlAsistente(pagina, texto) {
  await pagina.goto(`${T}/index.php`);
  await pagina.locator('#ai-assistant-wrapper summary').first().click();
  const previos = await pagina.locator('.ai-message.conversacion').count();
  const entrada = pagina.locator('.ai-chat-footer input');
  await entrada.fill(texto);
  const inicio = Date.now();
  await pagina.locator('.ai-chat-footer button').click();
  // El primer mensaje nuevo es la pregunta; después aparece «Escribiendo...» y luego la respuesta (o el aviso de error)
  const mensajes = pagina.locator('.ai-message.conversacion');
  await pagina.waitForFunction(n => {
    const lista = document.querySelectorAll('.ai-message.conversacion');
    return lista.length > n + 1 && !lista[lista.length - 1].textContent.trim().startsWith('Escribiendo');
  }, previos, { timeout: 60000 });
  const segundos = ((Date.now() - inicio) / 1000).toFixed(2);
  const respuesta = await mensajes.last().textContent();
  return { respuesta: respuesta.trim(), segundos };
}

async function responderTest(pagina, omitir = []) {
  const grupos = await pagina.locator('#formulario-test input[type=radio]').evaluateAll(
    els => [...new Set(els.map(e => e.name))]);
  for (const [i, nombre] of grupos.entries()) {
    if (omitir.includes(i + 1)) continue;
    // El radio está oculto y se marca con su etiqueta (escala Likert con estilo propio)
    const radio = pagina.locator(`input[name="${nombre}"][value="${(i % 5) + 1}"]`);
    const id = await radio.getAttribute('id');
    await pagina.locator(`label[for="${id}"]`).click();
  }
  return grupos.length;
}

async function main() {
  const navegador = await chromium.launch();
  const contexto = await navegador.newContext({ locale: 'es-CL' });
  const p = await contexto.newPage();
  const correo = `e2e-${Date.now()}@mi-ayudante.cl`;
  const clave = `Prueba-E2E-${Math.random().toString(36).slice(2, 10)}9!`;

  await caso('CP-01', 'Búsqueda con filtros', async () => {
    // La interfaz filtra por institución y modalidad (la jornada se muestra en cada tarjeta)
    await p.goto(`${T}/carreras.php`);
    await p.selectOption('#filtro-institucion', 'inacap');
    await p.waitForLoadState('load');
    await p.selectOption('#filtro-modalidad', 'online');
    await p.waitForLoadState('load');
    const tarjetas = p.locator('.career-card');
    const n = await tarjetas.count();
    const instituciones = await tarjetas.locator('.institution-name').allTextContents();
    const modalidades = await tarjetas.locator('.career-meta span:nth-child(2)').allTextContents();
    const ok = n > 0 && instituciones.every(t => /INACAP|Instituto Nacional/i.test(t))
      && modalidades.every(t => /online/i.test(t));
    return [ok, `INACAP + Online: ${n} tarjetas en la página 1, todas de INACAP y online: ${ok}`];
  });

  await caso('CP-02', 'Búsqueda sin resultados', async () => {
    await p.goto(`${T}/carreras.php?q=${encodeURIComponent('zzqx carrera inexistente')}`);
    const n = await p.locator('.career-card').count();
    const aviso = await p.getByText('No se encontraron carreras').isVisible();
    return [n === 0 && aviso, `0 tarjetas y mensaje «No se encontraron carreras…» visible: ${aviso}`];
  });

  const inacap = (await ofertas(p, 'institucion=inacap&q=Administraci%C3%B3n%20de%20Empresas')).find(o => o.valor_anual);
  const duoc = (await ofertas(p, 'institucion=duoc&q=Administraci%C3%B3n')).find(o => o.valor_anual && o.valor_matricula);

  await caso('CP-03', 'Comparación de dos ofertas (INACAP y Duoc UC)', async () => {
    await p.goto(`${T}/comparar.php?clear_comp=1`);
    await p.goto(`${T}/carreras.php?toggle_comp=${inacap.id}`);
    await p.goto(`${T}/carreras.php?toggle_comp=${duoc.id}`);
    const inicio = Date.now();
    await p.goto(`${T}/comparar.php`);
    const ms = Date.now() - inicio;
    const texto = await p.locator('main').innerText();
    const ok = texto.includes(inacap.carrera) && texto.includes(duoc.carrera)
      && texto.includes(clp(inacap.valor_anual)) && texto.includes(clp(duoc.valor_anual));
    return [ok, `oferta ${inacap.id} (INACAP) y ${duoc.id} (Duoc UC) con sus aranceles ${clp(inacap.valor_anual)} y ${clp(duoc.valor_anual)}; comparador cargado en ${ms} ms`];
  });

  await caso('CP-04', 'Comparación con dato faltante', async () => {
    await p.goto(`${T}/comparar.php?clear_comp=1`);
    await p.goto(`${T}/carreras.php?toggle_comp=${OFERTA_SIN_ARANCEL}`);
    await p.goto(`${T}/carreras.php?toggle_comp=${duoc.id}`);
    await p.goto(`${T}/comparar.php`);
    const texto = await p.locator('main').innerText();
    const ok = /Sin información/i.test(texto) && !/\$0 CLP/.test(texto) && texto.includes(clp(duoc.valor_anual));
    const lineas = texto.split('\n').map(l => l.trim()).filter(Boolean);
    const i = lineas.indexOf('Costo referencial');
    const fila = i >= 0 ? lineas.slice(i + 1, i + 3).join(' · ') : '?';
    await p.goto(`${T}/comparar.php?clear_comp=1`);
    return [ok, `oferta ${OFERTA_SIN_ARANCEL} (sin arancel) junto a la ${duoc.id}: el comparador muestra «${fila}»`];
  });

  await caso('CP-05', 'Test completo con sesión', async () => {
    await p.goto(`${T}/registro.php`);
    await p.fill('input[name=correo]', correo);
    await p.fill('input[name=nombre]', 'Prueba');
    await p.fill('input[name=apellidos]', 'E2E');
    await p.fill('input[name=password]', clave);
    await p.check('input[name=acepta_privacidad]');
    await p.check('input[name=mayor_14]');
    await Promise.all([p.waitForLoadState('load'), p.click('form[action="registro.php"] button[type=submit]')]);
    if (!/login\.php|index\.php|perfil\.php/.test(p.url())) await p.goto(`${T}/login.php`);
    if (/login\.php/.test(p.url())) {
      await p.fill('input[name=correo]', correo);
      await p.fill('input[name=password]', clave);
      await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
    }
    if (/aceptar_politica/.test(p.url())) {
      await p.locator('input[type=checkbox]').first().check().catch(() => {});
      await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
    }
    await p.goto(`${T}/pages/test.php?nuevo=1`);
    const n = await responderTest(p);
    await Promise.all([p.waitForLoadState('load'), p.click('#formulario-test [type=submit]')]);
    const titulo = (await p.locator('#titulo-resultado').textContent()).trim();
    const guardado = await p.locator('#resultado').getByText(/guardado/i).first().isVisible().catch(() => false);
    const areas = await p.locator('#resultado').innerText();
    const ok = n === 40 && titulo === 'Tu resultado' && guardado && /%/.test(areas);
    return [ok, `${n} preguntas respondidas con sesión; «${titulo}» con porcentajes por dimensión y área; guardado en la cuenta: ${guardado}`];
  });

  await caso('CP-06', 'Test incompleto', async () => {
    await p.goto(`${T}/pages/test.php?nuevo=1`);
    await responderTest(p, [5, 17, 33]);
    // 1) El navegador no envía el formulario: marca las preguntas obligatorias sin responder
    await p.click('#formulario-test [type=submit]');
    const invalidas = await p.locator('#formulario-test input[type=radio]:invalid').evaluateAll(
      els => new Set(els.map(e => e.name)).size);
    const sinResultado = (await p.locator('#titulo-resultado').count()) === 0;
    // 2) Aunque se salte la validación del navegador, el servidor no calcula y dice cuáles faltan
    await p.locator('#formulario-test').evaluate(f => { f.noValidate = true; });
    await Promise.all([p.waitForLoadState('load'), p.click('#formulario-test [type=submit]')]);
    const error = (await p.locator('.test-alerta-error').first().textContent()).trim();
    const ok = invalidas === 3 && sinResultado && /Faltan: 5, 17, 33/.test(error);
    return [ok, `navegador marca ${invalidas} preguntas pendientes y no envía; servidor responde «${error}»`];
  });

  await caso('CP-07', 'Asistente con consulta fuera de alcance', async () => {
    const { respuesta, segundos } = await preguntarAlAsistente(p, '¿Quién ganó el mundial de fútbol de 2022?');
    const ok = !/Argentina|Messi/i.test(respuesta) && /carrera|estudi|catálogo|ayudar/i.test(respuesta);
    return [ok, `(${segundos} s) «${respuesta.slice(0, 160)}»`];
  });

  await caso('CP-08', 'Asistente con dato disponible', async () => {
    const { respuesta, segundos } = await preguntarAlAsistente(p,
      `¿Cuál es el arancel anual de ${inacap.carrera} en INACAP sede ${inacap.sede}?`);
    const ok = respuesta.includes(clp(inacap.valor_anual)) && respuesta.includes(inacap.sede);
    return [ok, `(${segundos} s) esperado ${clp(inacap.valor_anual)} en ${inacap.sede}: «${respuesta.replace(/\s+/g, ' ').slice(0, 400)}»`];
  });

  await caso('CP-09', 'Asistente con dato ausente', async () => {
    const { respuesta, segundos } = await preguntarAlAsistente(p,
      '¿Cuál es el arancel de Administración Gastronómica de INACAP en la sede La Serena, jornada diurna?');
    const ok = /no (está|esta|tengo|cuento|aparece|encontr|se (encuentra|informa|publica))|sin información|no disponible|no hay información|no (se )?(ha )?publicad|no se especific|no (está|esta) (informad|especificad)/i.test(respuesta);
    return [ok, `(${segundos} s) «${respuesta.replace(/\s+/g, ' ').slice(0, 400)}»`];
  });

  await caso('CP-10', 'Falla de OpenAI', async () => {
    // Se simula la falla en el puente (chat.php responde 502 como cuando Django no obtiene respuesta de OpenAI)
    await p.route('**/chat.php', ruta => ruta.fulfill({
      status: 502, contentType: 'application/json',
      body: JSON.stringify({ error: 'El asistente no está disponible en este momento. Inténtalo más tarde.' }),
    }));
    const { respuesta } = await preguntarAlAsistente(p, 'Hola');
    await p.unroute('**/chat.php');
    const catalogo = await p.goto(`${T}/carreras.php`);
    const comparador = await p.goto(`${T}/comparar.php`);
    const ok = /no está disponible/i.test(respuesta) && catalogo.status() === 200 && comparador.status() === 200;
    return [ok, `widget muestra «${respuesta}»; catálogo ${catalogo.status()} y comparador ${comparador.status()}`];
  });

  // Limpieza: supresión de la cuenta de prueba (también prueba el derecho de supresión)
  let cuentaBorrada = 'no se creó';
  try {
    await p.goto(`${T}/perfil.php`);
    if (await p.locator('input[name=accion][value=eliminar_cuenta]').count()) {
      p.once('dialog', d => d.accept());
      const formulario = p.locator('form:has(input[name=accion][value=eliminar_cuenta])');
      await formulario.locator('input[name=password]').fill(clave);
      await Promise.all([p.waitForLoadState('load'), formulario.locator('button[type=submit]').click()]);
      cuentaBorrada = /cuenta_eliminada=1/.test(p.url()) ? 'eliminada' : `no confirmada (${p.url()})`;
    }
  } catch (e) {
    cuentaBorrada = `error al borrar: ${e.message.split('\n')[0]}`;
  }
  console.log(`Cuenta de prueba ${correo}: ${cuentaBorrada}`);
  await navegador.close();

  const fecha = new Date().toLocaleString('es-CL', { timeZone: 'America/Santiago' });
  const ok = resultados.filter(r => r.ok).length;
  const md = [
    `# Pruebas E2E CP-01 a CP-10`, '',
    `Sitio: ${BASE} · Fecha: ${fecha} · Resultado: ${ok} de ${resultados.length} OK`, '',
    '| Caso | Prueba | Resultado | Evidencia |', '|---|---|---|---|',
    ...resultados.map(r => `| ${r.cp} | ${r.nombre} | ${r.ok ? 'OK' : 'FALLA'} | ${r.evidencia.replaceAll('|', '/').replaceAll('\n', ' ')} |`),
    '', `Cuenta de prueba de CP-05: ${cuentaBorrada}.`, '',
  ].join('\n');
  fs.writeFileSync(SALIDA, md);
  console.log(`\n${ok}/${resultados.length} OK → ${SALIDA}`);
  process.exitCode = ok === resultados.length ? 0 : 1;
}

main().catch(error => {
  // Por ejemplo, el sitio no responde: se termina con error en vez de quedar esperando con el navegador abierto
  console.error(error);
  process.exit(1);
});
