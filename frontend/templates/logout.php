<?php
// Cerrar sesión: solo por POST con token CSRF (los menús usan boton_cerrar_sesion()).
// Antes bastaba un GET, así que cualquier sitio podía cerrar la sesión con una imagen o un enlace.
require_once __DIR__ . '/sesion.php';
require_once 'api.php';

if ($_SERVER['REQUEST_METHOD'] === 'POST' && csrf_valido()) {
    cerrar_sesion();
    header("Location: login.php");
    exit();
}

// GET o token inválido: no se cierra nada
header("Location: " . (isset($_SESSION['usuario']) ? "index.php" : "login.php"));
exit();
