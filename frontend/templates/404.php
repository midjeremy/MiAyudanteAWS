<?php
// Página de error del sitio: Nginx la muestra cuando una dirección no existe (404) o está bloqueada (403).
// Ver error_page en infraestructura_aws/servidor/nginx-miayudante-app.conf.
// Se ve bajo cualquier dirección (/login, /templates/pages/x.php), así que todos los enlaces son absolutos.
http_response_code(404);

// Solo se lee una sesión que ya exista: un robot que prueba direcciones al azar no crea sesiones nuevas
$usuario = null;
if (isset($_COOKIE[session_name()])) {
    session_start(['read_and_close' => true]);
    $usuario = $_SESSION['usuario'] ?? null;
    $csrf = $_SESSION['csrf'] ?? '';   // la sesión se abre solo para leer: no se crea un token nuevo aquí
}
$avatar = !empty($usuario['avatar']) ? $usuario['avatar'] : '/static/img/gato-avatar.png';
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Página no encontrada - Mi Ayudante</title>
    <link rel="icon" type="image/png" href="/static/img/Birrete.ico">
    <link rel="stylesheet" href="/static/css/carreras.css">
    <link rel="stylesheet" href="/static/css/404.css">
    <link rel="stylesheet" href="/static/css/responsive.css">
</head>
<body class="portal-body">

    <nav class="navbar">
        <div class="nav-brand">
            <span class="nav-logo-icon">🎓</span>
            <div class="nav-logo-text">
                <a href="/templates/index.php"><strong style="color: #000000;">Mi Ayudante</strong></a>
                <span>Tu futuro, nuestra guía</span>
            </div>
        </div>
        <ul class="nav-links">
            <li><a href="/templates/index.php">Inicio</a></li>
            <li><a href="/templates/carreras.php">Explorar carreras</a></li>
            <li><a href="/templates/comparar.php">Comparar</a></li>
            <li><a href="/templates/pages/test.php">Test vocacional</a></li>
        </ul>
        <div class="nav-actions">
            <?php if ($usuario): ?>
                <a href="/templates/guardados.php" class="btn-action-saved" title="Guardados">
                    <span>❤️</span> Guardados
                </a>
                <details class="user-menu-container">
                    <summary class="user-menu-btn" title="Perfil">
                        <img src="<?= htmlspecialchars($avatar) ?>" alt="Perfil" class="user-avatar-img">
                        <span class="dropdown-arrow">▼</span>
                    </summary>
                    <div class="user-dropdown">
                        <a href="/templates/perfil.php" class="dropdown-item">Perfil</a>
                        <div class="dropdown-divider"></div>
                        <?php if (!empty($csrf)): ?>
                            <form method="POST" action="/templates/logout.php" class="form-salir">
                                <input type="hidden" name="csrf" value="<?= htmlspecialchars($csrf) ?>">
                                <button type="submit" class="dropdown-item logout-item">Cerrar sesión</button>
                            </form>
                        <?php else: ?>
                            <!-- Sin token en la sesión: logout.php pide confirmar con un botón -->
                            <a href="/templates/logout.php" class="dropdown-item logout-item">Cerrar sesión</a>
                        <?php endif; ?>
                    </div>
                </details>
            <?php else: ?>
                <a href="/templates/login.php" class="btn-action-saved">Iniciar sesión</a>
            <?php endif; ?>
        </div>
    </nav>

    <main class="pagina-error">
        <p class="pagina-error-icono" aria-hidden="true">🧭</p>
        <h1>No encontramos esta página</h1>
        <p>Puede que la dirección esté mal escrita o que la página ya no exista.</p>
        <div class="pagina-error-acciones">
            <a href="/templates/index.php" class="pagina-error-boton principal">Ir al inicio</a>
            <a href="/templates/carreras.php" class="pagina-error-boton">Explorar carreras</a>
        </div>
    </main>

    <!-- FOOTER -->
    <footer class="footer">
        <p>© <?= date("Y") ?> Mi Ayudante</p>
        <p>Plataforma de orientación para estudiantes</p>
        <p class="footer-privacidad">Privacidad y datos personales: <a href="mailto:privacidad@mi-ayudante.cl">privacidad@mi-ayudante.cl</a> · <a href="/templates/privacidad.php">Política de privacidad</a></p>
    </footer>
    
</body>
</html>
