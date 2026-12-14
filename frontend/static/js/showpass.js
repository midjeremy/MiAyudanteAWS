document.querySelectorAll('.toggle-password').forEach(toggle => {
            const alternarVisibilidad = () => {
                const input = toggle.parentElement.querySelector('input');
                if (!input) return;

                const estaOculta = input.type === 'password';
                input.type = estaOculta ? 'text' : 'password';
                toggle.textContent = estaOculta ? '🙈' : '👁️';
                toggle.title = estaOculta ? 'Ocultar contraseña' : 'Mostrar contraseña';
                toggle.setAttribute('aria-label', toggle.title);
            };

            toggle.addEventListener('click', alternarVisibilidad);
            toggle.addEventListener('keydown', (e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    alternarVisibilidad();
                }
            });
        });