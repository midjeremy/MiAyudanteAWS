<?php
// Dirección interna de Django: en el servidor, PHP y Django están en la misma máquina (Nginx define
// MIAYUDANTE_API_URL=http://127.0.0.1:8000). Para probar en local contra producción, definir la variable
// con el dominio HTTPS (https://mi-ayudante.cl): la IP por HTTP responde 301 y cURL no lo sigue.
// No usar el dominio público como valor por defecto: Django vería la IP del propio servidor y todos los
// visitantes compartirían el mismo límite de intentos de login.
define('API_BASE_URL', getenv('MIAYUDANTE_API_URL') ?: 'http://127.0.0.1:8000');

// $espera: segundos máximos de la llamada. El asistente (chat.php) necesita más que el resto (50 s).
function api_solicitud(string $metodo, string $ruta, ?array $datos = null, ?string $token = null, int $espera = 5): array{
    $cabeceras = [
        'Accept: application/json',
        // Django limita los intentos de login por IP: se envía la del visitante
        'X-Forwarded-For: ' . ($_SERVER['REMOTE_ADDR'] ?? ''),
    ];
    if ($datos !== null) {
        $cabeceras[] = 'Content-Type: application/json';
    }
    if ($token !== null) {
        $cabeceras[] = 'Authorization: Bearer ' . $token;
    }

    $ch = curl_init(API_BASE_URL . $ruta);
    curl_setopt_array($ch,[
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => $espera,
        CURLOPT_CUSTOMREQUEST => $metodo,
        CURLOPT_HTTPHEADER => $cabeceras,
    ]);
    if ($datos !== null) {
        curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($datos));
    }
    $respuesta = curl_exec($ch);
    $codigo = curl_getinfo($ch, CURLINFO_HTTP_CODE);
    if ($respuesta === false) {
        // Deja el motivo real en el log de PHP (DNS, TLS, timeout...) en vez de fallar en silencio
        error_log('api_solicitud ' . $metodo . ' ' . $ruta . ': ' . curl_error($ch));
    }

    return [
        'codigo' => $codigo,
        'datos' => ($respuesta === false) ? null : json_decode($respuesta, true),
    ];
}

function api_get(string $ruta): ?array{
    $resultado = api_solicitud('GET', $ruta);
    return ($resultado['codigo'] === 200) ? $resultado['datos'] : null;
}

function api_post(string $ruta, array $datos, ?string $token = null): array{
    return api_solicitud('POST', $ruta, $datos, $token);
}

// Llamada con la sesión del usuario. Si el token de acceso venció (1 hora), lo renueva una vez con el de
// refresco (1 día) y repite la llamada. Sin sesión, o si la renovación falla, devuelve el 401 tal cual.
function api_con_sesion(string $metodo, string $ruta, ?array $datos = null): array{
    $token = $_SESSION['token_acceso'] ?? null;
    if (empty($token)) {
        return ['codigo' => 401, 'datos' => null];
    }
    $resultado = api_solicitud($metodo, $ruta, $datos, $token);
    if ($resultado['codigo'] === 401 && !empty($_SESSION['token_refresco'])) {
        $renovado = api_solicitud('POST', '/api/v1/auth/refresh/', ['refresh' => $_SESSION['token_refresco']]);
        if ($renovado['codigo'] === 200 && !empty($renovado['datos']['access'])) {
            $_SESSION['token_acceso'] = $renovado['datos']['access'];
            if (!empty($renovado['datos']['refresh'])) {
                $_SESSION['token_refresco'] = $renovado['datos']['refresh'];
            }
            $resultado = api_solicitud($metodo, $ruta, $datos, $_SESSION['token_acceso']);
        }
    }
    // [LEY 21.719] La cuenta no aceptó la versión vigente de la política: se le pedirá en la próxima página
    if ($resultado['codigo'] === 403 && ($resultado['datos']['codigo'] ?? '') === 'consentimiento_requerido') {
        $_SESSION['consentimiento_pendiente'] = true;
    }
    return $resultado;
}

// CSRF para los formularios sin token propio (login, registro y cerrar sesión): uno por sesión PHP.
// Con SameSite=Lax otro sitio ya no puede enviar la cookie por POST; el token cubre lo demás
// (subdominios, navegadores antiguos) y deja la protección explícita en el formulario.
function csrf_token(): string{
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(32));
    }
    return $_SESSION['csrf'];
}

function csrf_campo(): string{
    return '<input type="hidden" name="csrf" value="' . htmlspecialchars(csrf_token()) . '">';
}

function csrf_valido(): bool{
    return !empty($_SESSION['csrf']) && hash_equals($_SESSION['csrf'], (string) ($_POST['csrf'] ?? ''));
}

// Revoca los JWT en Django y borra la sesión PHP. Antes cerrar sesión era un enlace GET (logout.php):
// cualquier página o imagen externa podía cerrarle la sesión al usuario.
function cerrar_sesion(): void{
    if (!empty($_SESSION['token_refresco'])) {
        // Sin esto los tokens seguían sirviendo hasta vencer (1 hora el de acceso, 1 día el de refresco)
        api_con_sesion('POST', '/api/v1/auth/logout/', ['refresh' => $_SESSION['token_refresco']]);
    }
    $_SESSION = [];
    if (session_status() === PHP_SESSION_ACTIVE) {
        session_destroy();
    }
}

// La sesión venció del todo (ni el token de refresco sirve): se cierra y se pide iniciar sesión de nuevo
function sesion_expirada(): void{
    cerrar_sesion();
    header('Location: /templates/login.php?expirada=1');
    exit;
}

// Botón «Cerrar sesión»: formulario POST con token CSRF (ver .form-salir en responsive.css)
function form_cerrar_sesion(string $clase, string $texto = 'Cerrar sesión', string $accion = '/templates/logout.php'): string{
    return '<form method="POST" action="' . htmlspecialchars($accion) . '" class="form-salir">' . csrf_campo()
        . '<button type="submit" class="' . htmlspecialchars($clase) . '">' . htmlspecialchars($texto) . '</button></form>';
}

// [LEY 21.719] Mientras la cuenta no acepte la versión vigente de la política solo puede aceptarla, leerla,
// ejercer sus derechos (perfil: ver, descargar, corregir o borrar sus datos) o cerrar sesión. El resto de
// las páginas lleva a aceptar_politica.php. La API, por su parte, no guarda datos nuevos de esa cuenta.
const PAGINAS_SIN_CONSENTIMIENTO = [
    'aceptar_politica.php', 'privacidad.php', 'perfil.php', 'mis_datos.php', 'logout.php',
    'login.php', 'verificar_2fa.php', 'registro.php', 'recuperar.php', 'chat.php',
];

function exigir_consentimiento(): void{
    if (PHP_SAPI === 'cli' || session_status() !== PHP_SESSION_ACTIVE
        || empty($_SESSION['consentimiento_pendiente']) || empty($_SESSION['usuario'])) {
        return;
    }
    if (in_array(basename($_SERVER['SCRIPT_NAME'] ?? ''), PAGINAS_SIN_CONSENTIMIENTO, true)) {
        return;
    }
    header('Location: /templates/aceptar_politica.php');
    exit;
}

exigir_consentimiento();
