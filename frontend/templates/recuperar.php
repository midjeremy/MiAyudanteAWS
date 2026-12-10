<?php
session_start();
require_once 'api.php';

if (empty($_SESSION['csrf_token'])) {
    $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
}

$paso = 1; // 1 = Pedir correo | 2 = Verificar código | 3 = Nueva contraseña | 4 = Éxito
$error = "";
$info = "";
$correo = "";
$codigo_verificado = "";

if ($_SERVER["REQUEST_METHOD"] === "POST") {
    $csrf_post = $_POST["csrf_token"] ?? "";
    $accion = $_POST["accion"] ?? "solicitar";

    if (!hash_equals($_SESSION['csrf_token'], $csrf_post)) {
        $error = "La sesión del formulario expiró. Recarga la página e inténtalo de nuevo.";
    } elseif ($accion === "solicitar") {
        $correo = trim($_POST["correo"] ?? "");

        if (!filter_var($correo, FILTER_VALIDATE_EMAIL)) {
            $error = "Ingresa un correo electrónico válido.";
            $paso = 1;
        } else {
            $resultado = api_post('/api/v1/auth/password-reset/', ['correo' => $correo]);

            if ($resultado['codigo'] === 200) {
                $info = $resultado['datos']['detail'] ?? "Enviamos un código de 6 dígitos a tu correo.";
                $paso = 2;
            } else {
                $error = $resultado['datos']['detail'] ?? "No pudimos conectar con el servidor (HTTP " . $resultado['codigo'] . ").";
                $paso = 1;
            }
        }
    } elseif ($accion === "verificar") {
        $correo = trim($_POST["correo"] ?? "");
        $codigo_ingresado = trim($_POST["codigo"] ?? "");

        if (!preg_match('/^\d{6}$/', $codigo_ingresado)) {
            $error = "El código debe tener exactamente 6 dígitos numéricos.";
            $paso = 2;
        } else {
            $resultado = api_post('/api/v1/auth/password-reset/verify/', [
                'correo' => $correo,
                'codigo' => $codigo_ingresado,
            ]);

            if ($resultado['codigo'] === 200) {
                $codigo_verificado = $codigo_ingresado;
                $info = "Código verificado. Ahora define tu nueva contraseña.";
                $paso = 3;
            } else {
                $error = $resultado['datos']['detail'] ?? "El código ingresado no es válido.";
                $paso = 2;
            }
        }
    } elseif ($accion === "confirmar") {
        $correo = trim($_POST["correo"] ?? "");
        $codigo_verificado = trim($_POST["codigo"] ?? "");
        $nueva_password = $_POST["nueva_password"] ?? "";
        $confirmar_password = $_POST["confirmar_password"] ?? "";

        if (strlen($nueva_password) < 8) {
            $error = "La contraseña debe tener al menos 8 caracteres.";
            $paso = 3;
        } elseif ($nueva_password !== $confirmar_password) {
            $error = "Las contraseñas no coinciden.";
            $paso = 3;
        } else {
            $resultado = api_post('/api/v1/auth/password-reset/confirm/', [
                'correo'   => $correo,
                'codigo'   => $codigo_verificado,
                'password' => $nueva_password,
            ]);

            if ($resultado['codigo'] === 200) {
                $info = $resultado['datos']['detail'] ?? "Contraseña actualizada correctamente.";
                $paso = 4;
            } else {
                $error = $resultado['datos']['detail'] ?? "No se pudo actualizar la contraseña.";
                $paso = 3;
            }
        }
    }
}
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Recuperar Contraseña - Mi Ayudante</title>
    <style>
        * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
        body { background: #f1f5f9; display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; padding: 20px; }
        .card { background: #fff; width: 100%; max-width: 430px; padding: 32px; border-radius: 14px; border: 1px solid #e2e8f0; box-shadow: 0 8px 20px rgba(15, 23, 42, 0.06); }
        h2 { margin: 0 0 8px; color: #0f172a; font-size: 22px; }
        p.sub { margin: 0 0 20px; color: #64748b; font-size: 14px; line-height: 1.5; }
        .form-group { margin-bottom: 16px; }
        label { display: block; font-size: 13px; font-weight: 600; color: #334155; margin-bottom: 6px; }
        input[type="email"], input[type="text"], input[type="password"] {
            width: 100%; padding: 11px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 14px;
        }
        input.otp-input {
            text-align: center; font-size: 22px; font-weight: 700; letter-spacing: 6px;
        }
        .btn { width: 100%; padding: 11px; background: #4f46e5; color: #fff; border: none; border-radius: 8px; font-weight: 600; font-size: 14px; cursor: pointer; }
        .btn:hover { background: #4338ca; }
        .alert-error { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; padding: 10px 12px; border-radius: 8px; font-size: 13.5px; margin-bottom: 16px; }
        .alert-info { background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0; padding: 10px 12px; border-radius: 8px; font-size: 13.5px; margin-bottom: 16px; }
        .links-footer { margin-top: 16px; text-align: center; font-size: 13px; color: #64748b; }
        .links-footer a { color: #4f46e5; text-decoration: none; font-weight: 600; }
    </style>
</head>
<body>
    <div class="card">
        <?php if ($paso === 1): ?>
            <h2>¿Olvidaste tu contraseña?</h2>
            <p class="sub">Ingresa tu correo electrónico y te enviaremos un código de verificación de 6 dígitos.</p>

            <?php if ($error !== ""): ?><div class="alert-error"><?= htmlspecialchars($error) ?></div><?php endif; ?>

            <form method="POST" autocomplete="off">
                <input type="hidden" name="csrf_token" value="<?= htmlspecialchars($_SESSION['csrf_token']) ?>">
                <input type="hidden" name="accion" value="solicitar">

                <div class="form-group">
                    <label for="correo">Correo electrónico</label>
                    <input type="email" id="correo" name="correo" value="<?= htmlspecialchars($correo) ?>" placeholder="tu_correo@gmail.com" required>
                </div>

                <button type="submit" class="btn">Enviar código de verificación</button>
            </form>

        <?php elseif ($paso === 2): ?>
            <h2>Verifica tu correo</h2>
            <p class="sub">Ingresa el código de 6 dígitos enviado a <strong><?= htmlspecialchars($correo) ?></strong>.</p>

            <?php if ($info !== ""): ?><div class="alert-info"><?= htmlspecialchars($info) ?></div><?php endif; ?>
            <?php if ($error !== ""): ?><div class="alert-error"><?= htmlspecialchars($error) ?></div><?php endif; ?>

            <form method="POST" autocomplete="off">
                <input type="hidden" name="csrf_token" value="<?= htmlspecialchars($_SESSION['csrf_token']) ?>">
                <input type="hidden" name="accion" value="verificar">
                <input type="hidden" name="correo" value="<?= htmlspecialchars($correo) ?>">

                <div class="form-group">
                    <label for="codigo">Código de verificación</label>
                    <input type="text" id="codigo" name="codigo" class="otp-input" inputmode="numeric" pattern="\d{6}" maxlength="6" placeholder="000000" required autofocus>
                </div>

                <button type="submit" class="btn">Verificar código</button>
            </form>

            <div class="links-footer">
                <a href="recuperar.php">← Usar otro correo o reenviar código</a>
            </div>

        <?php elseif ($paso === 3): ?>
            <h2>Nueva contraseña</h2>
            <p class="sub">Crea una nueva clave de acceso para <strong><?= htmlspecialchars($correo) ?></strong>.</p>

            <?php if ($info !== ""): ?><div class="alert-info"><?= htmlspecialchars($info) ?></div><?php endif; ?>
            <?php if ($error !== ""): ?><div class="alert-error"><?= htmlspecialchars($error) ?></div><?php endif; ?>

            <form method="POST" autocomplete="off">
                <input type="hidden" name="csrf_token" value="<?= htmlspecialchars($_SESSION['csrf_token']) ?>">
                <input type="hidden" name="accion" value="confirmar">
                <input type="hidden" name="correo" value="<?= htmlspecialchars($correo) ?>">
                <input type="hidden" name="codigo" value="<?= htmlspecialchars($codigo_verificado) ?>">

                <div class="form-group">
                    <label for="nueva_password">Nueva contraseña</label>
                    <input type="password" id="nueva_password" name="nueva_password" minlength="8" required autofocus>
                </div>

                <div class="form-group">
                    <label for="confirmar_password">Confirmar contraseña</label>
                    <input type="password" id="confirmar_password" name="confirmar_password" minlength="8" required>
                </div>

                <button type="submit" class="btn">Cambiar contraseña</button>
            </form>

        <?php else: ?>
            <h2>¡Contraseña actualizada!</h2>
            <div class="alert-info"><?= htmlspecialchars($info) ?></div>
            <p class="sub">Ya puedes iniciar sesión con tu nueva contraseña.</p>
            <div class="links-footer">
                <a href="login.php">Volver al inicio</a>
            </div>
        <?php endif; ?>
    </div>
</body>
</html>