<?php
session_start();
require_once 'api.php';
require_once 'catalogo.php';
require_once 'favoritos.php';

$usuario = isset($_SESSION["usuario"]) ? $_SESSION["usuario"] : null;
$avatar = (!empty($usuario['avatar'])) ? $usuario['avatar'] : '/static/img/gato-avatar.png';

if (!isset($_SESSION['comparar']) || !is_array($_SESSION['comparar'])) {
    $_SESSION['comparar'] = [];
}

$oferta_id = max(0, intval($_GET['id'] ?? 0));
if ($oferta_id === 0) {
    header('Location: carreras.php');
    exit;
}

// Guardar o quitar de favoritos: POST con token CSRF (ver favoritos.php).
// Conserva la mención activa en la URL tras procesar el formulario o limpiar ?toggle_fav.
if (($usuario && favoritos_procesar_post()) || isset($_GET['toggle_fav'])) {
    $params_redir = ['id' => $oferta_id];
    $mencion_redir = trim((string) ($_GET['mencion'] ?? ''));
    if ($mencion_redir !== '') {
        $params_redir['mencion'] = $mencion_redir;
    }
    header('Location: detalle.php?' . http_build_query($params_redir));
    exit;
}

$resultado = api_solicitud('GET', '/api/v1/ofertas/' . $oferta_id . '/');
$respuesta = $resultado['codigo'] === 200 ? $resultado['datos'] : null;
$detalle = null;
$error_api = '';

if ($resultado['codigo'] === 404) {
    // La oferta no existe o la institución dejó de publicarla
    http_response_code(404);
    $error_api = 'Esta carrera no existe o ya no está disponible.';
} elseif ($respuesta === null || empty($respuesta['id'])) {
    $error_api = 'No se pudo cargar el detalle de la carrera. Verifica tu conexión o inténtalo más tarde.';
} else {
    $detalle = oferta_a_detalle($respuesta);
}

// 1. Detectar primero si el usuario seleccionó una mención específica por URL (?mencion=...)
$mencion_activa = '';
$malla_mencion_activa = null;
$mencion_param = trim((string) ($_GET['mencion'] ?? ''));

if ($mencion_param !== '' && !empty($detalle['menciones'])) {
    foreach ($detalle['menciones'] as $m_nombre) {
        if (mb_strtolower($m_nombre, 'UTF-8') === mb_strtolower($mencion_param, 'UTF-8')) {
            $mencion_activa = $m_nombre;
            break;
        }
    }
}

// 2. Verificar si esta combinación exacta (id + mención activa) ya está en el comparador
$en_comparador = false;
foreach ($_SESSION['comparar'] as $item_comp) {
    if (is_array($item_comp)) {
        $comp_id = intval($item_comp['id'] ?? 0);
        $comp_mencion = trim((string) ($item_comp['mencion'] ?? ''));
    } elseif (is_string($item_comp) && str_contains($item_comp, '::')) {
        [$id_s, $m_s] = explode('::', $item_comp, 2);
        $comp_id = intval($id_s);
        $comp_mencion = trim($m_s);
    } else {
        $comp_id = intval($item_comp);
        $comp_mencion = '';
    }

    if ($comp_id === $oferta_id && mb_strtolower($comp_mencion, 'UTF-8') === mb_strtolower($mencion_activa, 'UTF-8')) {
        $en_comparador = true;
        break;
    }
}
$total_comparando = count($_SESSION['comparar']);

// Buscar la malla PDF y digital específica de la mención seleccionada
if ($mencion_activa !== '' && !empty($detalle['mallas_menciones'])) {
    foreach ($detalle['mallas_menciones'] as $mm) {
        if (mb_strtolower($mm['nombre'], 'UTF-8') === mb_strtolower($mencion_activa, 'UTF-8')) {
            $malla_mencion_activa = $mm;
            break;
        }
    }
}

// Resolver enlaces principales de malla (prioriza la mención activa si existe)
$pdf_principal = ($malla_mencion_activa && !empty($malla_mencion_activa['malla_pdf']))
    ? $malla_mencion_activa['malla_pdf']
    : ($detalle['malla_pdf'] ?? '');

$url_malla_principal = ($malla_mencion_activa && !empty($malla_mencion_activa['malla_url']))
    ? $malla_mencion_activa['malla_url']
    : ($detalle['malla_url'] ?? '');

// Etiqueta y valor dinámicos para Matrícula
// Evita "Matrícula Anual: $ ... (semestral)" o repetir "(anual)"
$matricula_label = 'Matrícula:';
$matricula_valor = '';

if ($detalle) {
    $matricula_valor = trim((string) ($detalle['matricula'] ?? ''));
    $periodo_matricula = trim((string) ($respuesta['matricula_periodo'] ?? ''));

    // Si $detalle['matricula'] ya trae el periodo entre paréntesis, moverlo a la etiqueta
    $patron_periodo = '/\s*\((anual|semestral|mensual|bimestral|trimestral|cuatrimestral|única|unica)\)/iu';
    if (preg_match($patron_periodo, $matricula_valor, $m_mat)) {
        $periodo_matricula = $m_mat[1];
        $matricula_valor = trim(preg_replace($patron_periodo, '', $matricula_valor, 1));
    }

    $sin_dato_matricula = (
        $matricula_valor === ''
        || stripos($matricula_valor, 'no informad') !== false
        || stripos($matricula_valor, 'sin informaci') !== false
    );

    if (!$sin_dato_matricula && $periodo_matricula !== '') {
        $periodo_lower = mb_strtolower($periodo_matricula, 'UTF-8');
        $periodo_fmt = mb_strtoupper(mb_substr($periodo_lower, 0, 1, 'UTF-8'), 'UTF-8')
            . mb_substr($periodo_lower, 1, null, 'UTF-8');
        $matricula_label = 'Matrícula ' . $periodo_fmt . ':';
    }
}
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?= $detalle ? htmlspecialchars($detalle['nombre'] . ($mencion_activa !== '' ? ' - Mención ' . $mencion_activa : '')) . ' - Mi Ayudante' : 'Detalle de carrera - Mi Ayudante' ?></title>
    <link rel="icon" type="image/png" href="../static/img/Birrete.ico">
    <link rel="stylesheet" href="../static/css/carreras.css">
    <link rel="stylesheet" href="../static/css/detalle.css">
    <link rel="stylesheet" href="../static/css/responsive.css">
    <link rel="stylesheet" href="../static/css/chat.css">
    <script src="../static/js/chat.js" defer></script>
</head>
<body class="portal-body">

    <!-- BARRA DE NAVEGACIÓN SUPERIOR UNIFICADA -->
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
    <main class="main-container detalle-page">

        <div class="detalle-top-nav">
            <a href="carreras.php" class="link-volver">← Volver a explorar carreras</a>
            <?php if ($detalle && $detalle['carrera_id'] > 0): ?>
                <a href="carreras.php?carrera_id=<?= $detalle['carrera_id'] ?>" class="link-sedes">
                    Ver otras sedes de esta carrera
                </a>
            <?php endif; ?>
        </div>

        <?php if (!empty($error_api)): ?>
            <div class="detalle-error-box">
                <p><?= htmlspecialchars($error_api) ?></p>
                <a href="carreras.php" class="btn-navy-primary">Volver al catálogo</a>
            </div>
        <?php else: ?>

            <!-- ESTRUCTURA PRINCIPAL EN 2 COLUMNAS (IZQUIERDA: FICHA | DERECHA: DETALLES CLAVE) -->
            <div class="detalle-layout-grid">

                <!-- TARJETA IZQUIERDA -->
                <section class="detalle-card-principal">
                    <div class="card-top-bar">
                        <div class="institucion-brand-inline">
                            <span class="inst-icon-box <?= htmlspecialchars($detalle['inst_clave']) ?>">
                                <?= $detalle['inst_clave'] === 'duoc' ? 'D' : 'I' ?>
                            </span>
                            <span class="inst-brand-name"><?= htmlspecialchars($detalle['institucion']) ?></span>
                        </div>

                        <?php if ($usuario): ?>
                            <?php
                                $accion_fav = 'detalle.php?id=' . (int) $detalle['id']
                                    . ($mencion_activa !== '' ? '&mencion=' . urlencode($mencion_activa) : '');
                            ?>
                            <?= favorito_boton((int) $detalle['id'], $accion_fav, 'btn-circle-fav') ?>
                        <?php endif; ?>
                    </div>

                    <h1 class="carrera-titulo-principal">
                        <?= htmlspecialchars($detalle['nombre']) ?>
                        <?php if ($mencion_activa !== ''): ?>
                            <span class="mencion-titulo-sufijo">Mención <?= htmlspecialchars($mencion_activa) ?></span>
                        <?php endif; ?>
                    </h1>

                    <?php if (!empty($detalle['menciones'])): ?>
                        <div class="carrera-menciones">
                            <span class="carrera-menciones-label">Menciones disponibles:</span>
                            <?php foreach ($detalle['menciones'] as $mencion): ?>
                                <?php
                                    $es_mencion_activa = ($mencion_activa !== '' && strcasecmp($mencion_activa, $mencion) === 0);
                                    $href_mencion = $es_mencion_activa
                                        ? 'detalle.php?id=' . $detalle['id']
                                        : 'detalle.php?id=' . $detalle['id'] . '&mencion=' . urlencode($mencion);
                                ?>
                                <a href="<?= htmlspecialchars($href_mencion) ?>"
                                class="pill-mencion <?= $es_mencion_activa ? 'active' : '' ?>"
                                title="<?= $es_mencion_activa ? 'Volver a la carrera general' : 'Ver detalle con mención ' . htmlspecialchars($mencion) ?>">
                                    <?= htmlspecialchars($mencion) ?>
                                </a>
                            <?php endforeach; ?>

                            <?php if ($mencion_activa !== ''): ?>
                                <a href="detalle.php?id=<?= $detalle['id'] ?>" class="pill-mencion-reset">
                                    ✕ Ver carrera general
                                </a>
                            <?php endif; ?>
                        </div>
                    <?php endif; ?>

                    <p class="carrera-descripcion">
                        <?= nl2br(htmlspecialchars($detalle['descripcion'])) ?>
                        <?php if ($mencion_activa !== ''): ?>
                            <strong>Especialización seleccionada: Mención <?= htmlspecialchars($mencion_activa) ?>.</strong>
                        <?php endif; ?>
                    </p>

                    <div class="carrera-cta-row">
                        <?php if ($pdf_principal !== ''): ?>
                            <a href="<?= htmlspecialchars($pdf_principal) ?>"
                            target="_blank"
                            rel="noopener noreferrer"
                            class="btn-navy-primary">
                                Descargar Malla (PDF)<?= $mencion_activa !== '' ? ' · ' . htmlspecialchars($mencion_activa) : '' ?>
                            </a>
                        <?php endif; ?>

                        <?php if ($url_malla_principal !== ''): ?>
                            <a href="<?= htmlspecialchars($url_malla_principal) ?>"
                            target="_blank"
                            rel="noopener noreferrer"
                            class="btn-navy-outline">
                                Ver malla digital<?= $mencion_activa !== '' ? ' (' . htmlspecialchars($mencion_activa) . ')' : '' ?> ↗
                            </a>
                        <?php endif; ?>
                    </div>

                    <?php if (!empty($detalle['mallas_menciones'])): ?>
                        <div class="mallas-menciones">
                            <h3 class="mallas-menciones-titulo">Malla de cada mención</h3>
                            <ul>
                                <?php foreach ($detalle['mallas_menciones'] as $mm): ?>
                                    <?php $fila_activa = ($mencion_activa !== '' && strcasecmp($mencion_activa, $mm['nombre']) === 0); ?>
                                    <li class="<?= $fila_activa ? 'mencion-row-activa' : '' ?>">
                                        <a href="detalle.php?id=<?= $detalle['id'] ?>&mencion=<?= urlencode($mm['nombre']) ?>"
                                        class="mallas-menciones-nombre mallas-menciones-link">
                                            <?= htmlspecialchars($mm['nombre']) ?>
                                            <?= $fila_activa ? ' (Seleccionada)' : '' ?>
                                        </a>
                                        <?php if (!empty($mm['malla_pdf'])): ?>
                                            <a href="<?= htmlspecialchars($mm['malla_pdf']) ?>" target="_blank" rel="noopener noreferrer">PDF</a>
                                        <?php endif; ?>
                                        <?php if (!empty($mm['malla_url'])): ?>
                                            <a href="<?= htmlspecialchars($mm['malla_url']) ?>" target="_blank" rel="noopener noreferrer">Ver en el sitio ↗</a>
                                        <?php endif; ?>
                                    </li>
                                <?php endforeach; ?>
                            </ul>
                        </div>
                    <?php endif; ?>

                    <hr class="detalle-separador">

                    <!-- SECCIÓN INFERIOR: OBJETIVOS DE LA CARRERA -->
                    <div class="detalle-subcolumns">
                        <div class="subcol-bloque">
                            <div class="subcol-header">
                                <span class="subcol-icon" aria-hidden="true">🎯</span>
                                <h2>Objetivos de la Carrera</h2>
                                <span class="pill-navy-tag"><?= htmlspecialchars($detalle['objetivos_badge']) ?></span>
                            </div>
                            <ul class="detalle-bullet-list">
                                <?php foreach ($detalle['objetivos'] as $objetivo): ?>
                                    <li><?= htmlspecialchars($objetivo) ?></li>
                                <?php endforeach; ?>
                            </ul>
                        </div>
                    </div>
                </section>

                <!-- COLUMNA DERECHA (SIDEBAR) -->
                <aside class="detalle-sidebar-column">

                    <!-- TARJETA SUPERIOR: INSTITUCIÓN -->
                    <div class="sidebar-box sidebar-institucion-box">
                        <span class="inst-icon-box <?= htmlspecialchars($detalle['inst_clave']) ?>">
                            <?= $detalle['inst_clave'] === 'duoc' ? 'D' : 'I' ?>
                        </span>
                        <p>Institución: <strong><?= htmlspecialchars($detalle['institucion']) ?></strong></p>
                    </div>

                    <!-- TARJETA INFERIOR: DETALLES CLAVE Y BOTONES DE ACCIÓN -->
                    <div class="sidebar-box sidebar-claves-box">
                        <h2>Detalles Clave</h2>

                        <dl class="detalles-clave-lista">
                            <div class="clave-item">
                                <dt><?= htmlspecialchars($detalle['matricula_etiqueta']) ?>:</dt>
                                <dd><?= htmlspecialchars($detalle['matricula']) ?></dd>
                            </div>
                            <div class="clave-item">
                                <dt><?= htmlspecialchars($detalle['arancel_etiqueta']) ?>:</dt>
                                <dd>
                                    <?= htmlspecialchars($detalle['arancel']) ?>
                                    <?php if (!empty($detalle['arancel_calculado'])): ?>
                                        <small style="display: block; font-size: 12px; color: #64748b; font-weight: 400;">
                                            Referencial (calculado desde cuota mensual)
                                        </small>
                                    <?php endif; ?>
                                </dd>
                            </div>
                            <div class="clave-item">
                                <dt>Duración:</dt>
                                <dd><?= htmlspecialchars($detalle['duracion_texto']) ?></dd>
                            </div>
                            <div class="clave-item">
                                <dt>Campus:</dt>
                                <dd><?= htmlspecialchars($detalle['campus_texto']) ?></dd>
                            </div>
                            <div class="clave-item">
                                <dt>Modalidad:</dt>
                                <dd><?= htmlspecialchars($detalle['modalidad_texto']) ?></dd>
                            </div>
                            <?php if (!empty($detalle['menciones'])): ?>
                                <div class="clave-item">
                                    <dt><?= $mencion_activa !== '' ? 'Mención:' : 'Menciones:' ?></dt>
                                    <dd>
                                        <?php if ($mencion_activa !== ''): ?>
                                            <strong><?= htmlspecialchars($mencion_activa) ?></strong>
                                            <br>
                                            <a href="detalle.php?id=<?= $detalle['id'] ?>" style="font-size: 12px; color: #4f46e5; text-decoration: none;">
                                                Ver todas (<?= count($detalle['menciones']) ?>)
                                            </a>
                                        <?php else: ?>
                                            <?= htmlspecialchars(implode(' · ', $detalle['menciones'])) ?>
                                        <?php endif; ?>
                                    </dd>
                                </div>
                            <?php endif; ?>
                        </dl>

                        <div class="sidebar-botones-stack">
                            <?php if ($en_comparador): ?>
                                <a href="comparar.php" class="btn-navy-block">
                                    ✓ En el comparador (<?= $total_comparando ?>/2)
                                </a>
                            <?php else: ?>
                                <?php
                                    $params_agregar = ['agregar' => $detalle['id']];
                                    if ($mencion_activa !== '') {
                                        $params_agregar['mencion'] = $mencion_activa;
                                    }
                                ?>
                                <a href="comparar.php?<?= htmlspecialchars(http_build_query($params_agregar)) ?>" class="btn-navy-block">
                                    + Comparar <?= $mencion_activa !== '' ? 'Mención' : 'Carrera' ?>
                                </a>
                            <?php endif; ?>

                            <?php if ($pdf_principal !== ''): ?>
                                <a href="<?= htmlspecialchars($pdf_principal) ?>" class="btn-navy-block" download>
                                    Descargar Malla (PDF)
                                </a>
                            <?php endif; ?>
                            <?php if (!empty($detalle['url_carrera'])): ?>
                                <a href="<?= htmlspecialchars($detalle['url_carrera']) ?>" target="_blank"
                                   rel="noopener noreferrer" class="btn-navy-block">
                                    Ver carrera en <?= htmlspecialchars($detalle['institucion']) ?> ↗
                                </a>
                            <?php endif; ?>
                        </div>
                    </div>

                </aside>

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
                    ¡Hola! ¿Tienes dudas sobre la malla, sede o arancel de <?= $detalle ? htmlspecialchars($detalle['nombre']) : 'esta carrera' ?>?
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