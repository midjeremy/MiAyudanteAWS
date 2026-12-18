<?php
// Cerrar sesión solo por POST con token CSRF: un enlace o una imagen en otro sitio ya no puede cerrarla.
session_start();
require_once 'api.php';

$con_sesion = !empty($_SESSION['usuario']) || !empty($_SESSION['token_2fa']) || !empty($_SESSION['token_acceso']);

if ($_SERVER['REQUEST_METHOD'] === 'POST' && csrf_valido()) {
    cerrar_sesion();
    header('Location: index.php');
    exit;
}
if (!$con_sesion) {
    header('Location: index.php');
    exit;
}
// GET (un enlace antiguo o un marcador) o un POST sin token válido: se pide confirmar con un botón
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mi Ayudante - Cerrar sesión</title>
    <link rel="icon" type="image/png" href="/static/img/Birrete.ico">
    <link rel="stylesheet" href="/static/css/login.css">
    <link rel="stylesheet" href="/static/css/responsive.css">
</head>
<body class="login-body">
    <main style="min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 24px;">
        <div class="login-form-container" style="max-width: 420px; width: 100%; text-align: center;">
            <h1 style="font-size: 1.6rem; margin: 0 0 8px;">¿Cerrar sesión?</h1>
            <p class="login-subtitle">Tus carreras guardadas y tus resultados del test quedan en tu cuenta.</p>
            <?= form_cerrar_sesion('btn-submit', 'Cerrar sesión', 'logout.php') ?>
            <p class="register-redirect" style="margin-top: 16px;"><a href="index.php">Volver al inicio</a></p>
        </div>
    </main>
</body>
</html>
