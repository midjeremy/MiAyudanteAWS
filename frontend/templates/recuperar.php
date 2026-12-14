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
    <link rel="icon" type="image/png" href="../static/img/Birrete.ico">
    <link rel="stylesheet" href="../static/css/login.css">
    <link rel="stylesheet" href="../static/css/recuperar.css">
    <link rel="stylesheet" href="../static/css/responsive.css">
</head>
<body class="login-body">
    <div class="login-wrapper">
        <!-- Panel Izquierdo (Identidad visual compartida con Login y Registro) -->
        <div class="login-left">
            <div class="login-brand">
                <img src="../static/img/Birrete.ico" alt="Logo Mi Ayudante" class="brand-logo-img">
                <div class="logo-info">
                    <h2>Mi Ayudante</h2>
                    <span>Tu futuro, nuestra guía</span>
                </div>
            </div>

            <div class="login-hero-text">
                <h1>Recupera tu <span>acceso hoy</span></h1>
                <p>Restablece tu contraseña en pocos pasos para seguir explorando carreras y herramientas vocacionales.</p>
            </div>
        </div>

        <!-- Panel Derecho (Formulario por pasos) -->
        <div class="login-right">
            <div class="login-form-container">
                <?php if ($paso === 1): ?>
                    <h2>¿Olvidaste tu contraseña?</h2>
                    <p class="login-subtitle">Ingresa tu correo electrónico y te enviaremos un código de verificación de 6 dígitos.</p>

                    <?php if ($error !== ""): ?>
                        <div class="alert alert-error"><?= htmlspecialchars($error) ?></div>
                    <?php endif; ?>

                    <form method="POST" autocomplete="off">
                        <input type="hidden" name="csrf_token" value="<?= htmlspecialchars($_SESSION['csrf_token']) ?>">
                        <input type="hidden" name="accion" value="solicitar">

                        <div class="form-group">
                            <label for="correo">Correo electrónico</label>
                            <div class="input-with-icon">
                                <span class="input-icon" aria-hidden="true">✉️</span>
                                <input type="email" id="correo" name="correo" value="<?= htmlspecialchars($correo) ?>" placeholder="Ingresa tu correo electrónico" required autofocus>
                            </div>
                        </div>

                        <button type="submit" class="btn-submit">Enviar código de verificación</button>
                    </form>

                    <div class="register-redirect">
                        ¿Recordaste tu contraseña? <a href="login.php">Inicia sesión aquí</a>
                    </div>

                <?php elseif ($paso === 2): ?>
                    <h2>Verifica tu correo</h2>
                    <p class="login-subtitle">Ingresa el código de 6 dígitos enviado a <strong><?= htmlspecialchars($correo) ?></strong>.</p>

                    <?php if ($info !== ""): ?>
                        <div class="alert alert-info"><?= htmlspecialchars($info) ?></div>
                    <?php endif; ?>
                    <?php if ($error !== ""): ?>
                        <div class="alert alert-error"><?= htmlspecialchars($error) ?></div>
                    <?php endif; ?>

                    <form method="POST" autocomplete="off">
                        <input type="hidden" name="csrf_token" value="<?= htmlspecialchars($_SESSION['csrf_token']) ?>">
                        <input type="hidden" name="accion" value="verificar">
                        <input type="hidden" name="correo" value="<?= htmlspecialchars($correo) ?>">

                        <div class="form-group">
                            <label for="codigo">Código de verificación</label>
                            <div class="input-with-icon">
                                <span class="input-icon" aria-hidden="true">🔢</span>
                                <input type="text" id="codigo" name="codigo" class="otp-input" inputmode="numeric" pattern="\d{6}" maxlength="6" placeholder="000000" required autofocus>
                            </div>
                        </div>

                        <button type="submit" class="btn-submit">Verificar código</button>
                    </form>

                    <div class="register-redirect">
                        <a href="recuperar.php">← Usar otro correo o reenviar código</a>
                    </div>

                <?php elseif ($paso === 3): ?>
                    <h2>Nueva contraseña</h2>
                    <p class="login-subtitle">Crea una nueva clave de acceso para <strong><?= htmlspecialchars($correo) ?></strong>.</p>

                    <?php if ($info !== ""): ?>
                        <div class="alert alert-info"><?= htmlspecialchars($info) ?></div>
                    <?php endif; ?>
                    <?php if ($error !== ""): ?>
                        <div class="alert alert-error"><?= htmlspecialchars($error) ?></div>
                    <?php endif; ?>

                    <form method="POST" autocomplete="off">
                        <input type="hidden" name="csrf_token" value="<?= htmlspecialchars($_SESSION['csrf_token']) ?>">
                        <input type="hidden" name="accion" value="confirmar">
                        <input type="hidden" name="correo" value="<?= htmlspecialchars($correo) ?>">
                        <input type="hidden" name="codigo" value="<?= htmlspecialchars($codigo_verificado) ?>">

                        <div class="form-group">
                            <label for="nueva_password">Nueva contraseña</label>
                            <div class="input-with-icon">
                                <span class="input-icon" aria-hidden="true">🔒</span>
                                <input type="password" id="nueva_password" name="nueva_password" minlength="8" placeholder="Mínimo 8 caracteres" required autofocus>
                                <span class="toggle-password" data-target="nueva_password" title="Mostrar/ocultar contraseña">👁️</span>
                            </div>
                        </div>

                        <div class="form-group">
                            <label for="confirmar_password">Confirmar contraseña</label>
                            <div class="input-with-icon">
                                <span class="input-icon" aria-hidden="true">🔒</span>
                                <input type="password" id="confirmar_password" name="confirmar_password" minlength="8" placeholder="Repite tu nueva contraseña" required>
                                <span class="toggle-password" data-target="confirmar_password" title="Mostrar/ocultar contraseña">👁️</span>
                            </div>
                        </div>

                        <button type="submit" class="btn-submit">Cambiar contraseña</button>
                    </form>

                <?php else: ?>
                    <h2>¡Contraseña actualizada!</h2>
                    <p class="login-subtitle">Tu clave se ha restablecido correctamente. Ya puedes volver a entrar a tu cuenta.</p>

                    <?php if ($info !== ""): ?>
                        <div class="alert alert-info"><?= htmlspecialchars($info) ?></div>
                    <?php endif; ?>

                    <a href="login.php" class="btn-submit btn-link">Iniciar sesión</a>
                <?php endif; ?>
            </div>
        </div>
    </div>

    <script>
        // Mostrar / ocultar contraseña en el paso 3 (igual que en login.php)
        document.querySelectorAll('.toggle-password').forEach(toggle => {
            toggle.addEventListener('click', () => {
                const input = document.getElementById(toggle.dataset.target);
                if (!input) return;
                input.type = input.type === 'password' ? 'text' : 'password';
            });
        });

        // Permitir solo números en el código de 6 dígitos
        const otpInput = document.getElementById('codigo');
        if (otpInput) {
            otpInput.addEventListener('input', () => {
                otpInput.value = otpInput.value.replace(/\D/g, '').slice(0, 6);
            });
        }
    </script>
</body>
</html>