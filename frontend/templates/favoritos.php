<?php
// Carreras guardadas (favoritos). Requiere session_start() y api.php.
//
// Con sesión iniciada se guardan en la cuenta (Django, /api/v1/auth/favoritos/) y no se pierden al cerrar sesión.
// Sin sesión se guardan en la sesión PHP; al iniciar sesión se suben a la cuenta (siguen en
// $_SESSION['favoritos'] hasta que la API confirma que quedaron guardadas).
// Guardar y quitar se hace por POST con token CSRF: un enlace GET podía dispararse desde otro sitio.

function favoritos_en_cuenta(): bool{
    return !empty($_SESSION['usuario']) && !empty($_SESSION['token_acceso']);
}

function favoritos_csrf(): string{
    if (empty($_SESSION['csrf_favoritos'])) {
        $_SESSION['csrf_favoritos'] = bin2hex(random_bytes(16));
    }
    return $_SESSION['csrf_favoritos'];
}

function favoritos_csrf_valido(): bool{
    return !empty($_SESSION['csrf_favoritos'])
        && hash_equals($_SESSION['csrf_favoritos'], (string) ($_POST['csrf_fav'] ?? ''));
}

function favoritos_pendientes(): array{
    $ids = is_array($_SESSION['favoritos'] ?? null) ? $_SESSION['favoritos'] : [];
    return array_values(array_unique(array_filter(array_map('intval', $ids), fn($id) => $id > 0)));
}

// IDs de las ofertas guardadas. Se consultan una vez por petición.
function favoritos_ids(bool $recargar = false): array{
    static $cache = null;
    if ($cache !== null && !$recargar) {
        return $cache;
    }
    $pendientes = favoritos_pendientes();
    if (!favoritos_en_cuenta()) {
        return $cache = $pendientes;
    }

    if (!empty($pendientes)) {
        // Las guardadas antes de iniciar sesión pasan a la cuenta (404: ya no existe ninguna de esas ofertas)
        $subida = api_con_sesion('POST', '/api/v1/auth/favoritos/', ['oferta_ids' => array_slice($pendientes, 0, 100)]);
        if ($subida['codigo'] === 201 || $subida['codigo'] === 404) {
            $_SESSION['favoritos'] = [];
            $pendientes = [];
        }
    }

    $respuesta = api_con_sesion('GET', '/api/v1/auth/favoritos/');
    $en_cuenta = ($respuesta['codigo'] === 200) ? array_map('intval', $respuesta['datos']['ids'] ?? []) : [];
    return $cache = array_values(array_unique(array_merge($en_cuenta, $pendientes)));
}

function favorito_guardado(int $oferta_id): bool{
    return in_array($oferta_id, favoritos_ids(), true);
}

// Guarda la oferta si no estaba guardada, o la quita si lo estaba
function favorito_alternar(int $oferta_id): void{
    if ($oferta_id <= 0) {
        return;
    }
    $guardado = favorito_guardado($oferta_id);
    // Se quita siempre de la sesión: si estaba pendiente de subir, no debe volver a aparecer
    $_SESSION['favoritos'] = array_values(array_diff(favoritos_pendientes(), [$oferta_id]));

    if (favoritos_en_cuenta()) {
        $resultado = $guardado
            ? api_con_sesion('DELETE', '/api/v1/auth/favoritos/' . $oferta_id . '/')
            : api_con_sesion('POST', '/api/v1/auth/favoritos/', ['oferta_id' => $oferta_id]);
        // Si la API no responde, se guarda en la sesión y se sube en la próxima visita
        if (!$guardado && $resultado['codigo'] !== 201 && $resultado['codigo'] !== 404) {
            $_SESSION['favoritos'][] = $oferta_id;
        }
    } elseif (!$guardado) {
        $_SESSION['favoritos'][] = $oferta_id;
    }
    favoritos_ids(true);
}

// Atiende el POST del botón del corazón. Devuelve true si hubo uno (el llamador redirige).
function favoritos_procesar_post(): bool{
    if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !isset($_POST['toggle_fav'])) {
        return false;
    }
    if (favoritos_csrf_valido()) {
        favorito_alternar(intval($_POST['toggle_fav']));
    }
    return true;
}

// Formulario del corazón: $clase y $contenido según la página que lo muestra
function favorito_boton(int $oferta_id, string $accion, string $clase, string $estilo = ''): string{
    $guardado = favorito_guardado($oferta_id);
    $titulo = $guardado ? 'Quitar de guardados' : 'Guardar carrera';
    return '<form method="POST" action="' . htmlspecialchars($accion) . '" class="form-fav" style="display: contents;">'
        . '<input type="hidden" name="csrf_fav" value="' . htmlspecialchars(favoritos_csrf()) . '">'
        . '<input type="hidden" name="toggle_fav" value="' . $oferta_id . '">'
        . '<button type="submit" class="' . htmlspecialchars($clase . ($guardado ? ' saved' : '')) . '"'
        . ' title="' . $titulo . '" aria-label="' . $titulo . '" aria-pressed="' . ($guardado ? 'true' : 'false') . '"'
        . ($estilo !== '' ? ' style="' . htmlspecialchars($estilo) . '"' : '') . '>'
        . ($guardado ? '❤️' : '♡')
        . '</button></form>';
}
