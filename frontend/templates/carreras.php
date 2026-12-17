<?php
// INICIAR LA SESIÓN Y CARGAR LA API BFF
session_start();
require_once 'api.php';
require_once 'catalogo.php';
require_once 'favoritos.php';

$usuario = $_SESSION['usuario'] ?? null;
$avatar = (!empty($usuario['avatar'])) ? $usuario['avatar'] : '/static/img/gato-avatar.png';

if (!isset($_SESSION['comparar']) || !is_array($_SESSION['comparar'])) {
    $_SESSION['comparar'] = [];
}

/**
 * IDs de las ofertas en el comparador. comparar.php y detalle.php guardan cada ítem como
 * ['id' => int, 'mencion' => string]; versiones anteriores guardaban solo el número.
 */
function ids_en_comparador(): array {
    return array_map(
        fn($item) => is_array($item) ? intval($item['id'] ?? 0) : intval(explode('::', (string) $item)[0]),
        $_SESSION['comparar']
    );
}

// Guardar o quitar de favoritos: POST con token CSRF (ver favoritos.php).
// Un enlace antiguo con ?toggle_fav= ya no cambia nada: solo se limpia de la URL.
if (favoritos_procesar_post() || isset($_GET['toggle_fav'])) {
    $params = $_GET;
    unset($params['toggle_fav']);
    $url_limpia = 'carreras.php' . (!empty($params) ? '?' . http_build_query($params) : '');
    header("Location: " . $url_limpia);
    exit;
}

// Lógica para comparar (permite comparaciones cruzadas e internas libremente hasta 2 ítems)
if (isset($_GET['toggle_comp'])) {
    $id_comp = intval($_GET['toggle_comp']);
    $index = array_search($id_comp, ids_en_comparador(), true);
    
    if ($index !== false) {
        unset($_SESSION['comparar'][$index]);
        $_SESSION['comparar'] = array_values($_SESSION['comparar']);
    } else {
        if (count($_SESSION['comparar']) < 2) {
            $_SESSION['comparar'][] = ['id' => $id_comp, 'mencion' => ''];
        }
    }
    
    $params = $_GET;
    unset($params['toggle_comp']);
    $url_limpia = 'carreras.php' . (!empty($params) ? '?' . http_build_query($params) : '');
    header("Location: " . $url_limpia);
    exit;
}

// Limpiar lista de comparación
if (isset($_GET['clear_comp'])) {
    $_SESSION['comparar'] = [];
    $params = $_GET;
    unset($params['clear_comp']);
    $url_limpia = 'carreras.php' . (!empty($params) ? '?' . http_build_query($params) : '');
    header("Location: " . $url_limpia);
    exit;
}

// Dentro de una carrera, escribir otra búsqueda vuelve al catálogo completo (si no, la búsqueda nueva
// quedaba limitada a la carrera abierta y no encontraba nada). Cambiar solo los filtros sigue en la carrera.
if (isset($_GET['q_previa'])) {
    $params = $_GET;
    unset($params['q_previa'], $params['page']);
    if (trim($_GET['q'] ?? '') !== trim($_GET['q_previa'])) {
        unset($params['carrera_id']);
    }
    $params = array_filter($params, fn($valor) => $valor !== '');
    header('Location: carreras.php' . (!empty($params) ? '?' . http_build_query($params) : ''));
    exit;
}

// FILTROS DE BÚSQUEDA (Sin filtro de jornada en el buscador superior)
$busqueda       = isset($_GET['q']) ? trim($_GET['q']) : '';
$area           = isset($_GET['area']) ? $_GET['area'] : '';
$institucion    = isset($_GET['institucion']) ? $_GET['institucion'] : '';
$modalidad      = isset($_GET['modalidad']) ? $_GET['modalidad'] : '';
$region         = isset($_GET['region']) ? trim($_GET['region']) : '';
$pagina         = max(1, intval($_GET['page'] ?? 1));
$carrera_id     = max(0, intval($_GET['carrera_id'] ?? 0));

$vista          = ($carrera_id > 0) ? 'ofertas' : 'carreras';
$carrera_id_val = ($carrera_id > 0) ? $carrera_id : '';

$parametros = array_filter([
    'q'           => $busqueda,
    'institucion' => $institucion,
    'modalidad'   => $modalidad,
    'region'      => $region,
    'carrera_id'  => $carrera_id_val,
    'page'        => $pagina,
    'page_size'   => TAMANO_PAGINA,
], fn($valor) => $valor !== '');

// Área de estudio: las mismas 8 áreas del test vocacional (el resultado del test enlaza aquí con ?area=)
if ($area === 'diseno') {
    $area = 'arte';  // enlaces antiguos
}
if ($area !== '') {
    $parametros['area'] = $area;
}

$endpoint = ($vista === 'carreras') ? '/api/v1/carreras/?' : '/api/v1/ofertas/?';
$respuesta = api_get($endpoint . http_build_query($parametros));
if ($respuesta === null && $pagina > 1) {
    $pagina = 1;
    $parametros['page'] = 1;
    $respuesta = api_get($endpoint . http_build_query($parametros));
}
if ($respuesta === null) {
    $error_api = 'No se pudo cargar el catálogo. Inténtalo más tarde.';
    $respuesta = ['count' => 0, 'results' => []];
}

$filtros = api_get('/api/v1/filtros/') ?? ['sedes' => [], 'regiones' => []];

// MAPEAR TARJETAS EXTRAYENDO DIRECTAMENTE LA JORNADA (Diurno / Vespertino) DESDE LA API
$carreras = [];
foreach ($respuesta['results'] as $row) {
    $tarjeta = ($vista === 'carreras') ? carrera_a_tarjeta($row) : oferta_a_tarjeta($row);
    
    // Extraer jornada tanto si viene como string ('Diurno') o como lista (['Diurno', 'Vespertino'])
    $jornada_raw = $row['jornadas'] ?? $row['jornada'] ?? '';
    if (is_array($jornada_raw)) {
        $jornadas_limpias = array_filter(array_map('trim', $jornada_raw));
        $tarjeta['jornada_texto'] = implode(' / ', $jornadas_limpias);
    } else {
        $tarjeta['jornada_texto'] = trim((string) $jornada_raw);
    }
    
    $carreras[] = $tarjeta;
}

$total_resultados = $respuesta['count'];
$total_paginas = max(1, (int) ceil($total_resultados / TAMANO_PAGINA));

function enlace_pagina(int $numero): string {
    return 'carreras.php?' . http_build_query(array_merge($_GET, ['page' => $numero]));
}

// El comparador lee la selección (con su mención, si la hay) desde la sesión
$url_comparar_sesion = 'comparar.php';
$ids_comparando = ids_en_comparador();
?>

<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Explorar carreras - Mi Ayudante</title>
    <link rel="icon" type="image/png"  href="../static/img/Birrete.ico">
    <link rel="stylesheet" href="../static/css/carreras.css">
    <link rel="stylesheet" href="../static/css/responsive.css">
    <link rel="stylesheet" href="../static/css/chat.css">
    <script src="../static/js/chat.js" defer></script>
</head>
<body class="portal-body">

    <!-- BARRA DE NAVEGACIÓN SUPERIOR -->
    <nav class="navbar">
        <div class="nav-brand">
            <span class="nav-logo-icon">🎓</span>
            <div class="nav-logo-text">
                <a href="index.php">
                    <strong style="color: #000000;">Mi Ayudante</strong>
                </a>
                <span>Tu futuro, nuestra guía</span>
            </div>
        </div>
        <ul class="nav-links">
            <li><a href="index.php">Inicio</a></li>
            <li><a href="carreras.php" class="active">Explorar carreras</a></li>
            <li><a href="comparar.php">Comparar</a></li>
            <li><a href="pages/test.php">Test vocacional</a></li>
        </ul>
        <div class="nav-actions">
            <?php if ($usuario): ?>
                <a href="guardados.php" class="btn-action-saved" title="Guardados">
                    <span>❤️</span> Guardados
                </a>
                <details class="user-menu-container">
                    <summary class="user-menu-btn" title="Perfil">
                        <img src="<?= htmlspecialchars($avatar) ?>" alt="Perfil" class="user-avatar-img">
                        <span class="dropdown-arrow">▼</span>
                    </summary>
                    <div class="user-dropdown">
                        <a href="perfil.php" class="dropdown-item">Perfil</a>
                        <div class="dropdown-divider"></div>
                        <a href="logout.php" class="dropdown-item logout-item">Cerrar sesión</a>
                    </div>
                </details>
            <?php else: ?>
                <a href="login.php" class="btn-action-saved">Iniciar sesión</a>
            <?php endif; ?>
        </div>
    </nav>

    <!-- CONTENEDOR PRINCIPAL -->
    <main class="main-container">
        
        <header class="page-header">
            <h1>Explorar carreras</h1>
            <p>Compara carreras y ofertas entre INACAP y Duoc UC.</p>
        </header>

        <?php if (!empty($error_api)): ?>
            <div style="background-color: #fee2e2; border: 1px solid #ef4444; color: #b91c1c; padding: 12px 16px; border-radius: 8px; margin-bottom: 20px; font-size: 14px;">
                <?= htmlspecialchars($error_api) ?>
            </div>
        <?php endif; ?>

        <!-- BANDEJA FLOTANTE DE COMPARACIÓN -->
        <?php if (!empty($_SESSION['comparar'])): ?>
            <div style="background: #eef2ff; border: 1px solid #c7d2fe; padding: 14px 20px; border-radius: 12px; margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                <div style="font-size: 14px; color: #3730a3;">
                    <strong>⚖️ Comparador activo:</strong> Tienes <strong><?= count($_SESSION['comparar']) ?></strong> de 2 ofertas seleccionadas. 
                    <?php if (count($_SESSION['comparar']) === 1): ?>
                        <span>Selecciona otra opción para contrastarlas.</span>
                    <?php endif; ?>
                </div>
                <div style="display: flex; gap: 15px; align-items: center;">
                    <a href="carreras.php?clear_comp=1" style="font-size: 14px; color: #0f172a; font-weight: 600; text-decoration: none;">Limpiar</a>
                    <a href="<?= htmlspecialchars($url_comparar_sesion) ?>" style="background-color: #4f46e5; color: white; text-decoration: none; padding: 8px 16px; border-radius: 8px; font-weight: 600; font-size: 14px;">
                        Comparar ahora (<?= count($_SESSION['comparar']) ?>/2) →
                    </a>
                </div>
            </div>
        <?php endif; ?>

        <!-- FILTROS -->
        <section class="search-filter-section">
            <form action="carreras.php" method="GET" class="search-form">
                <?php if ($carrera_id > 0): ?>
                    <input type="hidden" name="carrera_id" value="<?= $carrera_id ?>">
                    <input type="hidden" name="q_previa" value="<?= htmlspecialchars($busqueda) ?>">
                <?php endif; ?>
                
                <div class="main-search-bar">
                    <label for="filtro-q" class="sr-only">Buscar carrera</label>
                    <input type="text" id="filtro-q" name="q" value="<?= htmlspecialchars($busqueda) ?>" placeholder="Buscar carrera (ej. Informática, Diseño...)">
                    <button type="submit" class="btn-search" aria-label="Buscar">🔍</button>
                </div>

                <div class="filters-row">
                    <div class="filter-group">
                        <label for="filtro-area">Área de estudio</label>
                        <select id="filtro-area" name="area" onchange="this.form.submit()">
                            <option value="">Todas</option>
                            <?php foreach ($filtros['areas'] ?? [] as $opcion_area): ?>
                                <option value="<?= htmlspecialchars($opcion_area['clave']) ?>" <?= $area === $opcion_area['clave'] ? 'selected' : '' ?>><?= htmlspecialchars($opcion_area['nombre']) ?></option>
                            <?php endforeach; ?>
                        </select>
                    </div>

                    <div class="filter-group">
                        <label for="filtro-institucion">Institución</label>
                        <select id="filtro-institucion" name="institucion" onchange="this.form.submit()">
                            <option value="">Todas</option>
                            <option value="inacap" <?= $institucion === 'inacap' ? 'selected' : '' ?>>INACAP</option>
                            <option value="duoc" <?= $institucion === 'duoc' ? 'selected' : '' ?>>Duoc UC</option>
                        </select>
                    </div>

                    <div class="filter-group">
                        <label for="filtro-modalidad">Modalidad</label>
                        <select id="filtro-modalidad" name="modalidad" onchange="this.form.submit()">
                            <option value="">Todas</option>
                            <option value="presencial" <?= $modalidad === 'presencial' ? 'selected' : '' ?>>Presencial</option>
                            <option value="online" <?= $modalidad === 'online' ? 'selected' : '' ?>>Online</option>
                        </select>
                    </div>

                    <div class="filter-group">
                        <label for="filtro-region">Región</label>
                        <select id="filtro-region" name="region" onchange="this.form.submit()">
                            <option value="">Todas</option>
                            <?php foreach ($filtros['regiones'] ?? [] as $opcion_region): ?>
                                <?php if ($opcion_region === 'Online') continue; ?>
                                <option value="<?= htmlspecialchars($opcion_region) ?>" <?= $region === $opcion_region ? 'selected' : '' ?>><?= htmlspecialchars($opcion_region) ?></option>
                            <?php endforeach; ?>
                        </select>
                    </div>

                    <a href="carreras.php" class="btn-reset-filters">Limpiar filtros</a>
                </div>
            </form>
        </section>

        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
            <div class="results-count">
                <strong><?= $total_resultados ?></strong> <?= $vista === 'carreras' ? 'carreras encontradas' : 'ofertas encontradas' ?>
                <?php if ($carrera_id > 0): ?>
                    <?php 
                        $query_volver = $_GET;
                        unset($query_volver['carrera_id']);
                        $link_volver = 'carreras.php' . (!empty($query_volver) ? '?' . http_build_query($query_volver) : '');
                    ?>
                    · <a href="<?= htmlspecialchars($link_volver) ?>">← Volver a las carreras filtradas</a>
                <?php endif; ?>
            </div>
        </div>

        <!-- LISTA -->
        <section class="careers-list">
            <?php if ($total_resultados > 0): ?>
                <?php foreach ($carreras as $carrera): ?>
                    <?php 
                        $en_comparador = in_array(intval($carrera['id']), $ids_comparando, true);

                        // El corazón envía un POST a esta misma página, conservando los filtros actuales
                        $accion_fav = 'carreras.php' . (!empty($_GET) ? '?' . http_build_query($_GET) : '');

                        $query_comp = $_GET;
                        $query_comp['toggle_comp'] = $carrera['id'];
                        $link_comparar = 'carreras.php?' . http_build_query($query_comp);

                        $query_sedes = $_GET;
                        $query_sedes['carrera_id'] = $carrera['id'];
                        unset($query_sedes['page']);
                        $link_ver_sedes = 'carreras.php?' . http_build_query($query_sedes);
                    ?>
                    
                    <div class="career-card" style="position: relative; padding-right: 45px;">
                        
                        <div class="card-left-content">
                            <div class="institution-logo <?= htmlspecialchars($carrera['logo_clase']) ?>">
                                <?= htmlspecialchars($carrera['logo_texto']) ?>
                            </div>

                            <div class="career-details">
                                <h2><a href="<?= !empty($carrera['es_carrera']) ? htmlspecialchars($link_ver_sedes) : 'detalle.php?id=' . $carrera['id'] ?>"><?= htmlspecialchars($carrera['nombre']) ?></a></h2>
                                <p class="institution-name"><?= htmlspecialchars($carrera['institucion']) ?></p>
                                <?php if (!empty($carrera['menciones'])): ?>
                                    <p class="career-menciones" title="Menciones que publica la institución">
                                        🎓 <?= count($carrera['menciones']) === 1 ? 'Mención' : 'Menciones' ?>:
                                        <?= htmlspecialchars(implode(' · ', $carrera['menciones'])) ?>
                                    </p>
                                <?php endif; ?>

                                <div class="career-meta">
                                    <span>📍 <?= htmlspecialchars($carrera['ubicacion']) ?></span>
                                    <span>📖 <?= htmlspecialchars($carrera['modalidad']) ?></span>
                                    
                                    <!-- JORNADA (Diurno / Vespertino) A LA DERECHA DE MODALIDAD -->
                                    <?php if (!empty($carrera['jornada_texto'])): ?>
                                        <span>🕒 <?= htmlspecialchars($carrera['jornada_texto']) ?></span>
                                    <?php endif; ?>

                                    <span>⏱ <?= htmlspecialchars($carrera['duracion']) ?></span>
                                </div>
                            </div>
                        </div>

                        <div class="card-right-content">
                            <div class="price-box">
                                <strong><?= htmlspecialchars($carrera['arancel']) ?></strong>
                                <span><?= htmlspecialchars($carrera['arancel_periodo']) ?></span>
                            </div>

                            <!-- CONTENEDOR DE BOTONES UNIFICADOS Y COMPACTOS (125px) -->
                            <div style="display: flex; flex-direction: column; gap: 6px; align-items: stretch; width: 125px;">
                                <?php if (!empty($carrera['es_carrera'])): ?>
                                    <a href="<?= htmlspecialchars($link_ver_sedes) ?>" class="btn-details" style="text-align: center; padding: 6px 10px; font-size: 13px; box-sizing: border-box;">Ver sedes</a>
                                <?php else: ?>
                                    <a href="detalle.php?id=<?= $carrera['id'] ?>" class="btn-details" style="text-align: center; padding: 6px 10px; font-size: 13px; box-sizing: border-box; display: block; width: 100%;">Ver detalles</a>
                                    
                                    <a href="<?= htmlspecialchars($link_comparar) ?>" style="font-size: 12px; padding: 6px 10px; border-radius: 6px; text-decoration: none; font-weight: 600; text-align: center; display: block; width: 100%; box-sizing: border-box; border: 1px solid #4f46e5; <?= $en_comparador ? 'background-color: #4f46e5; color: #ffffff;' : 'background-color: #ffffff; color: #4f46e5;' ?>">
                                        <?= $en_comparador ? '✓ Comparando' : '+ Comparar' ?>
                                    </a>
                                <?php endif; ?>
                            </div>
                        </div>

                        <!-- CORAZÓN EXACTAMENTE EN LA ESQUINA SUPERIOR DERECHA -->
                         <?php if ($usuario && empty($carrera['es_carrera'])): ?>
                            <?= favorito_boton((int) $carrera['id'], $accion_fav, 'btn-heart',
                                'top: 12px; right: 15px; width: 32px; height: 32px; display: flex; align-items: center; justify-content: center; padding: 0;') ?>
                        <?php endif; ?>


                    </div>
                <?php endforeach; ?>
            <?php else: ?>
                <div style="background: white; padding: 40px; text-align: center; border-radius: 14px; border: 1px solid #e2e8f0;">
                    <p style="color: #64748b; font-size: 15px;">No se encontraron carreras que coincidan con tu búsqueda.</p>
                </div>
            <?php endif; ?>
        </section>

        <!-- PAGINACIÓN -->
        <?php if ($total_paginas > 1): ?>
        <div class="pagination">
            <a href="<?= $pagina > 1 ? htmlspecialchars(enlace_pagina($pagina - 1)) : '#' ?>" class="page-nav">&lt;</a>
            <?php for ($numero = max(1, $pagina - 2); $numero <= min($total_paginas, $pagina + 2); $numero++): ?>
                <a href="<?= htmlspecialchars(enlace_pagina($numero)) ?>" class="page-num <?= $numero === $pagina ? 'active' : '' ?>"><?= $numero ?></a>
            <?php endfor; ?>
            <a href="<?= $pagina < $total_paginas ? htmlspecialchars(enlace_pagina($pagina + 1)) : '#' ?>" class="page-nav">&gt;</a>
        </div>
        <?php endif; ?>

    </main>

    <!-- FOOTER -->
    <footer class="footer">
        <p>© <?= date("Y") ?> Mi Ayudante</p>
        <p>Plataforma de orientación para estudiantes</p>
        <p class="footer-privacidad">Privacidad y datos personales: <a href="mailto:privacidad@mi-ayudante.cl">privacidad@mi-ayudante.cl</a> · <a href="/templates/privacidad.php">Política de privacidad</a></p>
    </footer>

    <!-- ASISTENTE DE IA FLOTANTE -->
    <details id="ai-assistant-wrapper">
        <summary id="ai-toggle-btn">
            <span>🤖</span> Asistente IA
        </summary>
        
        <div class="ai-chat-box">
            <div class="ai-chat-header">
                <div class="ai-header-title">
                    <span>🤖</span>
                    <div>
                        <strong>Asistente Virtual IA</strong>
                        <span>Orientación vocacional</span>
                    </div>
                </div>
            </div>

            <div class="ai-chat-body">
                <div class="ai-message bot">
                    ¡Hola! ¿Buscas alguna carrera en particular o necesitas ayuda con los filtros?
                </div>
            </div>

            <form class="ai-chat-footer">
                <input type="text" placeholder="Escribe tu duda aquí..." aria-label="Escribe tu duda" maxlength="500" autocomplete="off" required>
                <button type="submit" aria-label="Enviar mensaje">➤</button>
            </form>
        </div>
    </details>

</body>
</html>