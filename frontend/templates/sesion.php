<?php
// Sesión PHP con cookies seguras y token CSRF común. Cada página lo incluye en vez de llamar a session_start().
//
// - use_strict_mode: PHP rechaza identificadores de sesión que no creó él (evita la fijación de sesión).
// - use_only_cookies / sin trans_sid: el identificador nunca viaja en la URL.
// - Cookie HttpOnly (JavaScript no la lee), SameSite=Lax (no se envía en POST desde otros sitios) y Secure con HTTPS.

if (session_status() === PHP_SESSION_NONE) {
    // Nginx termina el TLS y le pasa HTTPS=on a PHP-FPM (fastcgi.conf)
    $https = !empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off';
    ini_set('session.use_strict_mode', '1');
    ini_set('session.use_only_cookies', '1');
    ini_set('session.use_trans_sid', '0');
    session_set_cookie_params([
        'lifetime' => 0,
        'path' => '/',
        'secure' => $https,
        'httponly' => true,
        'samesite' => 'Lax',
    ]);
    session_start();
}

// Token CSRF de la sesión, para los formularios que no tienen uno propio (login, registro, cerrar sesión)
function csrf_token(): string{
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(16));
    }
    return $_SESSION['csrf'];
}

function csrf_campo(): string{
    return '<input type="hidden" name="csrf" value="' . htmlspecialchars(csrf_token()) . '">';
}

function csrf_valido(): bool{
    return !empty($_SESSION['csrf']) && hash_equals($_SESSION['csrf'], (string) ($_POST['csrf'] ?? ''));
}

// Revoca los JWT en Django y destruye la sesión (y su cookie). Requiere api.php.
function cerrar_sesion(): void{
    if (!empty($_SESSION['token_acceso']) || !empty($_SESSION['token_refresco'])) {
        api_post('/api/v1/auth/logout/', ['refresh' => $_SESSION['token_refresco'] ?? ''], $_SESSION['token_acceso'] ?? null);
    }
    $_SESSION = [];
    $parametros = session_get_cookie_params();
    setcookie(session_name(), '', [
        'expires' => time() - 3600,
        'path' => $parametros['path'],
        'domain' => $parametros['domain'],
        'secure' => $parametros['secure'],
        'httponly' => $parametros['httponly'],
        'samesite' => $parametros['samesite'] ?: 'Lax',
    ]);
    session_destroy();
}

// Botón "Cerrar sesión": un formulario POST con token CSRF (un enlace GET se podía disparar desde otro sitio)
function boton_cerrar_sesion(string $clase, string $texto = 'Cerrar sesión', string $accion = 'logout.php'): string{
    return '<form method="POST" action="' . htmlspecialchars($accion) . '" class="form-cerrar-sesion">'
        . csrf_campo()
        . '<button type="submit" class="' . htmlspecialchars($clase) . '">' . htmlspecialchars($texto) . '</button>'
        . '</form>';
}
