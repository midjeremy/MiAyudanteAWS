<?php
// INICIAR LA SESIÓN Y CARGAR EL BFF (api.php)
session_start();
require_once 'api.php';
require_once 'catalogo.php';
require_once 'favoritos.php';

$usuario = isset($_SESSION["usuario"]) ? $_SESSION["usuario"] : null;
$avatar = (!empty($usuario['avatar'])) ? $usuario['avatar'] : '/static/img/gato-avatar.png';

if ($usuario && favoritos_procesar_post()) {
    header("Location: comparar.php");
    exit;
}

/**
 * Normaliza cualquier entrada de comparación (int, string o array)
 * al formato estándar ['id' => int, 'mencion' => string].
 */
function normalizar_item_comparar($item): ?array {
    if (is_array($item)) {
        $id = intval($item['id'] ?? 0);
        $mencion = trim((string) ($item['mencion'] ?? ''));
    } elseif (is_string($item) && str_contains($item, '::')) {
        [$id_str, $mencion_str] = explode('::', $item, 2);
        $id = intval($id_str);
        $mencion = trim($mencion_str);
    } else {
        $id = intval($item);
        $mencion = '';
    }

    return $id > 0 ? ['id' => $id, 'mencion' => $mencion] : null;
}

function clave_unica_comparar(array $item): string {
    return $item['id'] . '::' . mb_strtolower($item['mencion'], 'UTF-8');
}

// Normalizar y deduplicar la sesión por (id + mención)
if (!isset($_SESSION['comparar']) || !is_array($_SESSION['comparar'])) {
    $_SESSION['comparar'] = [];
}

$lista_normalizada = [];
$claves_vistas = [];
foreach ($_SESSION['comparar'] as $raw_item) {
    $norm = normalizar_item_comparar($raw_item);
    if ($norm !== null) {
        $clave = clave_unica_comparar($norm);
        if (!isset($claves_vistas[$clave])) {
            $claves_vistas[$clave] = true;
            $lista_normalizada[] = $norm;
        }
    }
}
$_SESSION['comparar'] = $lista_normalizada;

// AGREGAR UNA CARRERA (Y SU MENCIÓN OPCIONAL) DESDE DETALLE SIN BORRAR LA PREVIA
if (isset($_GET['agregar'])) {
    $id_agregar = intval($_GET['agregar']);
    $mencion_agregar = trim((string) ($_GET['mencion'] ?? ''));

    if ($id_agregar > 0) {
        $nuevo_item = ['id' => $id_agregar, 'mencion' => $mencion_agregar];
        $nueva_clave = clave_unica_comparar($nuevo_item);

        $ya_existe = false;
        foreach ($_SESSION['comparar'] as $existente) {
            if (clave_unica_comparar($existente) === $nueva_clave) {
                $ya_existe = true;
                break;
            }
        }

        if (!$ya_existe) {
            if (count($_SESSION['comparar']) >= 2) {
                array_shift($_SESSION['comparar']);
            }
            $_SESSION['comparar'][] = $nuevo_item;
        }
    }
    header("Location: comparar.php");
    exit;
}

// LÓGICA PARA ELIMINAR UNA CARRERA AL PRESIONAR LA "✖" (por índice o por id)
if (isset($_GET['remover_idx'])) {
    $idx_remover = intval($_GET['remover_idx']);
    if (isset($_SESSION['comparar'][$idx_remover])) {
        unset($_SESSION['comparar'][$idx_remover]);
        $_SESSION['comparar'] = array_values($_SESSION['comparar']);
    }
    header("Location: comparar.php");
    exit;
}

if (isset($_GET['remover'])) {
    $id_a_remover = intval($_GET['remover']);
    $_SESSION['comparar'] = array_values(array_filter(
        $_SESSION['comparar'],
        fn($item) => $item['id'] !== $id_a_remover
    ));
    header("Location: comparar.php");
    exit;
}

// Limpiar todo el comparador
if (isset($_GET['clear_comp'])) {
    $_SESSION['comparar'] = [];
    header("Location: comparar.php");
    exit;
}

// LEER LOS IDs DESDE URL (GET) SIN PISAR UNA SELECCIÓN PREVIA CON MENCIÓN
if (isset($_GET['ids']) && !empty($_GET['ids'])) {
    $raw_ids = is_string($_GET['ids']) ? explode(',', $_GET['ids']) : (array) $_GET['ids'];
    $items_url = [];
    foreach ($raw_ids as $r) {
        $norm = normalizar_item_comparar($r);
        if ($norm !== null) {
            $items_url[] = $norm;
        }
    }

    if (count($items_url) === 1 && count($_SESSION['comparar']) === 1) {
        $clave_actual = clave_unica_comparar($_SESSION['comparar'][0]);
        $clave_url = clave_unica_comparar($items_url[0]);
        if ($clave_actual !== $clave_url && $_SESSION['comparar'][0]['id'] !== $items_url[0]['id']) {
            $_SESSION['comparar'][] = $items_url[0];
        }
    } elseif (!empty($items_url)) {
        // Conservar menciones si los IDs coinciden con lo que ya estaba en sesión
        $nuevos = [];
        foreach (array_slice($items_url, 0, 2) as $it_url) {
            $encontrado = null;
            foreach ($_SESSION['comparar'] as $it_ses) {
                if ($it_ses['id'] === $it_url['id'] && ($it_url['mencion'] === '' || $it_ses['mencion'] === $it_url['mencion'])) {
                    $encontrado = $it_ses;
                    break;
                }
            }
            $nuevos[] = $encontrado ?? $it_url;
        }
        $_SESSION['comparar'] = $nuevos;
    }
}

$items_seleccionados = array_slice($_SESSION['comparar'], 0, 2);
$ids_unicos = array_values(array_unique(array_column($items_seleccionados, 'id')));

// PEDIR A DJANGO LAS OFERTAS SELECCIONADAS
$filas_indexadas = [];
if (!empty($ids_unicos)) {
    $respuesta = api_get('/api/v1/ofertas/?' . http_build_query(['ids' => implode(',', $ids_unicos)]));
    
    if (empty($respuesta['results'])) {
        $catalogo_raw = api_get('/api/v1/catalogo/');
        if (is_array($catalogo_raw)) {
            $respuesta = ['results' => $catalogo_raw];
        }
    }

    $resultados_api = $respuesta['results'] ?? (is_array($respuesta) ? $respuesta : []);
    foreach ($resultados_api as $row) {
        $id_row = intval($row['id'] ?? 0);
        if (in_array($id_row, $ids_unicos, true)) {
            $filas_indexadas[$id_row] = $row;
        }
    }

    // Completar con detalle individual si falta título o si alguna selección tiene mención específica
    foreach ($items_seleccionados as $it) {
        $id_sel = $it['id'];
        $row = $filas_indexadas[$id_sel] ?? null;
        $titulo_detectado = trim((string) (
            $row['titulo']
            ?? $row['titulo_profesional']
            ?? $row['titulo_otorgado']
            ?? $row['grado_academico']
            ?? ''
        ));

        $necesita_detalle = ($row === null)
            || ($titulo_detectado === '')
            || ($it['mencion'] !== '' && empty($row['mallas_menciones']));

        if ($necesita_detalle) {
            $detalle_api = api_get('/api/v1/ofertas/' . $id_sel . '/');
            if (is_array($detalle_api) && !empty($detalle_api['id'])) {
                $filas_indexadas[$id_sel] = array_merge($row ?? [], $detalle_api);
            }
        }
    }
}

// CONSTRUIR LAS TARJETAS RESPETANDO EL ORDEN Y LA MENCIÓN DE CADA SLOT
$carreras_seleccionadas = [];
$paleta_colores = [
    ['tema_color' => 'card-purple', 'badge_color' => 'badge-purple'],
    ['tema_color' => 'card-teal', 'badge_color' => 'badge-teal']
];

foreach ($items_seleccionados as $idx => $item_sel) {
    $id_sel = $item_sel['id'];
    $mencion_sel = $item_sel['mencion'];
    $row = $filas_indexadas[$id_sel] ?? null;

    if ($row === null) {
        continue;
    }

    // Detección robusta de la institución
    $inst_codigo = strtolower($row['institucion_codigo'] ?? '');
    $inst_nombre = strtolower($row['institucion'] ?? '');
    $es_duoc = str_contains($inst_nombre, 'duoc') || $inst_codigo === 'duoc';

    $arancel = arancel_de_oferta($row);
    $nombre_carrera = trim((string) ($row['carrera'] ?? $row['nombre'] ?? ''));
    $nivel_titulo = trim((string) ($row['nivel'] ?? $row['tipo_titulo'] ?? 'No informado'));

    $titulo_detectado = trim((string) (
        $row['titulo']
        ?? $row['titulo_profesional']
        ?? $row['titulo_otorgado']
        ?? $row['grado_academico']
        ?? ''
    ));
    $titulo_final = $titulo_detectado !== ''
        ? $titulo_detectado
        : ($nombre_carrera !== '' ? $nombre_carrera : 'No informado');

    // Resolver malla y nombre exacto de la mención seleccionada
    $menciones_disponibles = menciones_de($row);
    $mencion_valida = '';
    $link_malla = url_segura($row['malla_url'] ?? '') ?: ruta_api_segura($row['malla_pdf_url'] ?? '');

    if ($mencion_sel !== '') {
        foreach ($menciones_disponibles as $m_nom) {
            if (mb_strtolower($m_nom, 'UTF-8') === mb_strtolower($mencion_sel, 'UTF-8')) {
                $mencion_valida = $m_nom;
                break;
            }
        }
        if ($mencion_valida === '') {
            $mencion_valida = $mencion_sel;
        }

        // Buscar la malla específica de esa mención
        foreach ($row['mallas_menciones'] ?? [] as $mm) {
            if (is_array($mm) && mb_strtolower(trim((string) ($mm['nombre'] ?? '')), 'UTF-8') === mb_strtolower($mencion_valida, 'UTF-8')) {
                $url_m = url_segura($mm['malla_url'] ?? '');
                $pdf_m = ruta_api_segura($mm['malla_pdf_url'] ?? '');
                if ($url_m !== '') {
                    $link_malla = $url_m;
                } elseif ($pdf_m !== '') {
                    $link_malla = $pdf_m;
                }
                break;
            }
        }
    }

    if ($mencion_valida !== '') {
        $mencion_texto = 'Mención ' . $mencion_valida;
        $mencion_subtexto = 'Especialidad seleccionada';
    } elseif (!empty($menciones_disponibles)) {
        $mencion_texto = implode(' · ', $menciones_disponibles);
        $mencion_subtexto = count($menciones_disponibles) . ' menciones disponibles';
    } else {
        $mencion_texto = 'Sin mención';
        $mencion_subtexto = 'Plan común';
    }

    $estilo = $paleta_colores[$idx % count($paleta_colores)];

    $carreras_seleccionadas[] = [
        'slot_idx' => $idx,
        'id' => $id_sel,
        'institucion' => $row['institucion'] ?? '',
        'nombre' => $nombre_carrera,
        'mencion' => $mencion_valida,
        'mencion_texto' => $mencion_texto,
        'mencion_subtexto' => $mencion_subtexto,
        'sede_nombre' => $row['sede'] ?? '',
        'sede_ubicacion' => $row['region'] ?? 'Región no informada',
        'logo_text' => $es_duoc ? 'DuocUC' : 'inacap',
        'logo_class' => $es_duoc ? 'duoc-logo' : 'square-logo',
        'arancel' => $arancel['monto'],
        // «$X CLP», o «Sin información» si no está publicado (antes mostraba «$0 CLP»)
        'arancel_texto' => $arancel['monto'] > 0 ? $arancel['texto'] . ' CLP' : $arancel['texto'],
        'arancel_periodo' => $arancel['periodo'],
        'duracion_anos' => duracion_de_oferta($row),
        'duracion_publicada' => ($row['duracion_texto'] ?? '') ?: '-',
        'titulo' => $titulo_final,
        'tipo_titulo' => $nivel_titulo,
        'modalidad' => $row['modalidad'] ?? 'No informada',
        'jornada' => $row['jornada'] ?? 'No informada',
        'link_malla' => $link_malla,
        'tema_color' => $estilo['tema_color'],
        'badge_color' => $estilo['badge_color'],
    ];
}

$carrera1 = $carreras_seleccionadas[0] ?? null;
$carrera2 = $carreras_seleccionadas[1] ?? null;
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Comparar Carreras - Mi Ayudante</title>
    <link rel="stylesheet" href="../static/css/comparar.css">
    <link rel="stylesheet" href="../static/css/responsive.css">
    <link rel="stylesheet" href="../static/css/chat.css">
    <script src="../static/js/chat.js" defer></script>
</head>
<body class="app-body">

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
            <li><a href="carreras.php">Explorar carreras</a></li>
            <li><a href="comparar.php" class="active">Comparar</a></li>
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
            <div>
                <h1>Comparar carreras</h1>
                <p>Compara ofertas académicas o menciones de forma interna o cruzada entre instituciones.</p>
            </div>
        </header>

        <div class="comparison-grid">
            
            <!-- BARRA LATERAL -->
            <aside class="sidebar">
                <div class="sidebar-card">
                    <h3>Mis comparaciones</h3>
                    <p class="subtitle">Duoc UC e INACAP</p>

                    <?php 
                    $contador_sidebar = 1;
                    if (count($carreras_seleccionadas) > 0):
                        foreach ($carreras_seleccionadas as $carrera_sidebar): 
                    ?>
                        <div class="selected-career">
                            <div class="career-number <?= $carrera_sidebar['badge_color'] ?>"><?= $contador_sidebar ?></div>
                            <div class="career-info">
                                <strong><?= htmlspecialchars($carrera_sidebar['nombre']) ?></strong>
                                <?php if ($carrera_sidebar['mencion'] !== ''): ?>
                                    <span class="sidebar-mencion-tag">Mención <?= htmlspecialchars($carrera_sidebar['mencion']) ?></span>
                                <?php endif; ?>
                                <span><?= htmlspecialchars($carrera_sidebar['institucion']) ?></span>
                            </div>
                            <!-- BOTÓN DE ELIMINAR (X) POR ÍNDICE DE SLOT -->
                            <a href="comparar.php?remover_idx=<?= $carrera_sidebar['slot_idx'] ?>" class="btn-remove" title="Quitar" style="text-decoration: none;">✖</a>
                        </div>
                    <?php 
                        $contador_sidebar++;
                        endforeach; 
                    else:
                    ?>
                        <p style="font-size: 13px; color: #64748b; margin-top: 15px;">Ninguna carrera seleccionada.</p>
                    <?php endif; ?>

                    <a href="comparar.php?clear_comp=1" class="btn-clear" style="display: block; text-align: center; text-decoration: none;">🗑 Limpiar todo</a>
                </div>

                <!-- BUSCADOR FUNCIONAL EN EL SIDEBAR -->
                <div class="sidebar-card">
                    <h3>Agregar carrera</h3>
                    <form action="carreras.php" method="GET">
                        <div class="search-box">
                            <span class="search-icon">🔍</span>
                            <label for="agregar-q" class="sr-only">Buscar carrera para agregar</label>
                            <input type="text" id="agregar-q" name="q" placeholder="Buscar carrera..." autocomplete="off">
                        </div>
                        <button type="submit" class="btn-primary-full" style="width: 100%; margin-top: 10px; cursor: pointer;">Explorar carreras</button>
                    </form>
                </div>

                <div class="info-box">
                    <h4>💡 Comparación flexible</h4>
                    <p>Puedes comparar dos menciones de una misma carrera o contrastar opciones entre Duoc UC e INACAP.</p>
                </div>
            </aside>

            <!-- ÁREA DE COMPARACIÓN -->
            <section class="comparison-content">
                
                <?php if ($carrera1 && $carrera2): ?>
                
                <div class="comparison-headers">
                    <!-- Tarjeta 1 -->
                    <div class="header-card <?= $carrera1['tema_color'] ?>">
                        <div class="card-top">
                            <div class="inst-logo <?= $carrera1['logo_class'] ?>"><?= $carrera1['logo_text'] ?></div>
                            <?php if ($usuario): ?>
                                <?= favorito_boton(
                                    (int) $carrera1['id'],
                                    'comparar.php',
                                    'heart-icon',
                                    'background: transparent; border: none; padding: 0; cursor: pointer; line-height: 1;'
                                ) ?>
                            <?php endif; ?>
                        </div>
                        <span class="inst-name"><?= htmlspecialchars($carrera1['institucion']) ?></span>
                        <h2><?= htmlspecialchars($carrera1['nombre']) ?></h2>
                        <?php if ($carrera1['mencion'] !== ''): ?>
                            <div class="header-mencion-pill">Mención <?= htmlspecialchars($carrera1['mencion']) ?></div>
                        <?php endif; ?>
                        <p>Sede <?= htmlspecialchars($carrera1['sede_nombre']) ?></p>
                    </div>

                    <!-- Insignia VS -->
                    <div class="vs-badge">VS</div>

                    <!-- Tarjeta 2 -->
                    <div class="header-card <?= $carrera2['tema_color'] ?>">
                        <div class="card-top">
                            <div class="inst-logo <?= $carrera2['logo_class'] ?>"><?= $carrera2['logo_text'] ?></div>
                            <?php if ($usuario): ?>
                                <?= favorito_boton(
                                    (int) $carrera2['id'],
                                    'comparar.php',
                                    'heart-icon',
                                    'background: transparent; border: none; padding: 0; cursor: pointer; line-height: 1;'
                                ) ?>
                            <?php endif; ?>
                        </div>
                        <span class="inst-name"><?= htmlspecialchars($carrera2['institucion']) ?></span>
                        <h2><?= htmlspecialchars($carrera2['nombre']) ?></h2>
                        <?php if ($carrera2['mencion'] !== ''): ?>
                            <div class="header-mencion-pill">Mención <?= htmlspecialchars($carrera2['mencion']) ?></div>
                        <?php endif; ?>
                        <p>Sede <?= htmlspecialchars($carrera2['sede_nombre']) ?></p>
                    </div>
                </div>

                <!-- TABLA COMPARATIVA -->
                <div class="comparison-table">

                    <div class="compare-row">
                        <div class="feature-label">
                            <span class="icon">🎯</span>
                            <div>
                                <strong>Mención</strong>
                                <span>Especialidad elegida</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera1['mencion_texto']) ?></strong>
                            <span><?= htmlspecialchars($carrera1['mencion_subtexto']) ?></span>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera2['mencion_texto']) ?></strong>
                            <span><?= htmlspecialchars($carrera2['mencion_subtexto']) ?></span>
                        </div>
                    </div>
                    
                    <div class="compare-row">
                        <div class="feature-label">
                            <span class="icon">💰</span>
                            <div>
                                <strong>Arancel</strong>
                                <span>Costo referencial</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera1['arancel_texto']) ?></strong>
                            <span><?= htmlspecialchars($carrera1['arancel_periodo']) ?></span>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera2['arancel_texto']) ?></strong>
                            <span><?= htmlspecialchars($carrera2['arancel_periodo']) ?></span>
                        </div>
                    </div>

                    <div class="compare-row">
                        <div class="feature-label">
                            <span class="icon">⏱</span>
                            <div>
                                <strong>Duración</strong>
                                <span>Tiempo de estudio</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera1['duracion_anos']) ?></strong>
                            <span><?= htmlspecialchars($carrera1['duracion_publicada']) ?></span>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera2['duracion_anos']) ?></strong>
                            <span><?= htmlspecialchars($carrera2['duracion_publicada']) ?></span>
                        </div>
                    </div>

                    <div class="compare-row">
                        <div class="feature-label">
                            <span class="icon">📜</span>
                            <div>
                                <strong>Título</strong>
                                <span>Grado otorgado</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera1['titulo']) ?></strong>
                            <span><?= htmlspecialchars($carrera1['tipo_titulo']) ?></span>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera2['titulo']) ?></strong>
                            <span><?= htmlspecialchars($carrera2['tipo_titulo']) ?></span>
                        </div>
                    </div>

                    <div class="compare-row">
                        <div class="feature-label">
                            <span class="icon">📖</span>
                            <div>
                                <strong>Modalidad</strong>
                                <span>Formato de estudio</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera1['modalidad']) ?></strong>
                            <span><?= htmlspecialchars($carrera1['jornada']) ?></span>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera2['modalidad']) ?></strong>
                            <span><?= htmlspecialchars($carrera2['jornada']) ?></span>
                        </div>
                    </div>

                    <div class="compare-row">
                        <div class="feature-label">
                            <span class="icon">📍</span>
                            <div>
                                <strong>Sede</strong>
                                <span>Ubicación</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera1['sede_nombre']) ?></strong>
                            <span><?= htmlspecialchars($carrera1['sede_ubicacion']) ?></span>
                        </div>
                        <div class="feature-value">
                            <strong><?= htmlspecialchars($carrera2['sede_nombre']) ?></strong>
                            <span><?= htmlspecialchars($carrera2['sede_ubicacion']) ?></span>
                        </div>
                    </div>

                    <div class="compare-row border-none">
                        <div class="feature-label">
                            <span class="icon">🎓</span>
                            <div>
                                <strong>Malla curricular</strong>
                                <span>Plan de estudio</span>
                            </div>
                        </div>
                        <div class="feature-value">
                            <?php if ($carrera1['link_malla'] !== ''): ?>
                                <a href="<?= htmlspecialchars($carrera1['link_malla']) ?>" target="_blank" rel="noopener noreferrer" class="btn-outline-small" style="text-decoration: none;">
                                    Ver malla<?= $carrera1['mencion'] !== '' ? ' (' . htmlspecialchars($carrera1['mencion']) . ')' : ' curricular' ?> ↗
                                </a>
                            <?php else: ?>
                                <span>No publicada</span>
                            <?php endif; ?>
                        </div>
                        <div class="feature-value">
                            <?php if ($carrera2['link_malla'] !== ''): ?>
                                <a href="<?= htmlspecialchars($carrera2['link_malla']) ?>" target="_blank" rel="noopener noreferrer" class="btn-outline-small" style="text-decoration: none;">
                                    Ver malla<?= $carrera2['mencion'] !== '' ? ' (' . htmlspecialchars($carrera2['mencion']) . ')' : ' curricular' ?> ↗
                                </a>
                            <?php else: ?>
                                <span>No publicada</span>
                            <?php endif; ?>
                        </div>
                    </div>
                </div>

                <div class="bottom-actions">
                    <button class="btn-outline" onclick="window.location.href='carreras.php'">← Volver a resultados</button>
                    <button class="btn-primary">⭐ Ver recomendaciones</button>
                </div>

                <?php else: ?>
                    <div style="padding: 60px; text-align:center; background-color: #fff; border-radius: 12px; border: 1px solid #e2e8f0;">
                        <h2 style="color: #334155; margin-bottom: 15px;">Necesitas 2 carreras para comparar</h2>
                        <p style="color: #64748b; margin-bottom: 25px;">Selecciona 2 carreras o 2 menciones distintas para verlas lado a lado.</p>
                        <a href="carreras.php" class="btn-primary" style="text-decoration: none; padding: 10px 20px;">Volver a Explorar Carreras</a>
                    </div>
                <?php endif; ?>

            </section>
        </div>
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
                    ¡Hola! Veo que estás comparando carreras. ¿Te ayudo a analizar cuál se adapta mejor a tu presupuesto o jornada?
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