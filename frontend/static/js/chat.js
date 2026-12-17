// Asistente de IA: conecta el widget flotante con templates/chat.php
(function () {
    const widget = document.getElementById('ai-assistant-wrapper');
    if (!widget) {
        return;
    }

    const URL_CHAT = '/templates/chat.php';
    const CLAVE_HISTORIAL = 'miayudante_chat';
    const MAX_TURNOS = 10; // Debe coincidir con MAX_TURNOS_HISTORIAL en chatbot/views.py
    const ERROR_CONEXION = 'No pudimos conectar con el asistente. Revisa tu conexión e inténtalo de nuevo.';

    const cuerpo = widget.querySelector('.ai-chat-body');
    const formulario = widget.querySelector('.ai-chat-footer');
    const entrada = formulario.querySelector('input');
    const boton = formulario.querySelector('button');

    cuerpo.setAttribute('aria-live', 'polite');

    // En celular (mismo corte que responsive.css) el chat ocupa la pantalla y se ajusta al teclado
    const movil = window.matchMedia('(max-width: 600px)');

    // [LEY 21.719] Aviso antes de escribir: los mensajes se procesan en OpenAI (EE. UU., transferencia
    // internacional) y no se guardan en Mi Ayudante. Se inserta aquí para que aparezca en todas las
    // páginas que tienen el widget, sin editar cada .php. Estilos en línea porque esas páginas no
    // cargan privacidad.css.
    const aviso = document.createElement('p');
    aviso.className = 'ai-aviso-privacidad';
    aviso.style.cssText = 'font-size:11.5px;line-height:1.4;color:#64748b;background:#f8fafc;'
        + 'border-top:1px solid #e2e8f0;margin:0;padding:8px 12px;';
    aviso.append('No escribas datos personales como tu RUT, dirección o información de salud. '
        + 'Tus mensajes se procesan con OpenAI (EE. UU.) y Mi Ayudante no los guarda. ');
    const enlace = document.createElement('a');
    enlace.href = '/templates/privacidad.php';
    enlace.target = '_blank';
    enlace.textContent = 'Más información';
    enlace.style.color = '#6b21a8';
    aviso.appendChild(enlace);
    formulario.parentNode.insertBefore(aviso, formulario);

    // Botón X en la cabecera para cerrar el chat sin tener que volver al botón flotante.
    // Se inserta aquí, igual que el aviso, para que aparezca en todas las páginas con el widget.
    const cerrar = document.createElement('button');
    cerrar.type = 'button';
    cerrar.className = 'ai-chat-cerrar';
    cerrar.setAttribute('aria-label', 'Cerrar asistente');
    cerrar.title = 'Cerrar';
    cerrar.textContent = '✕';
    cerrar.addEventListener('click', function () {
        widget.open = false;
        widget.querySelector('summary').focus();
    });
    widget.querySelector('.ai-chat-header').appendChild(cerrar);

    // sessionStorage puede fallar en modo privado: el chat sigue funcionando sin guardar
    function leerHistorial() {
        try {
            const guardado = JSON.parse(sessionStorage.getItem(CLAVE_HISTORIAL));
            return Array.isArray(guardado) ? guardado : [];
        } catch (error) {
            return [];
        }
    }

    function guardarHistorial() {
        try {
            sessionStorage.setItem(CLAVE_HISTORIAL, JSON.stringify(historial));
        } catch (error) {
            // Sin almacenamiento la conversación solo dura hasta cambiar de página
        }
    }

    function agregarMensaje(texto, clase) {
        const mensaje = document.createElement('div');
        mensaje.className = 'ai-message conversacion ' + clase;
        // textContent evita que una respuesta se interprete como HTML
        mensaje.textContent = texto;
        cuerpo.appendChild(mensaje);
        bajarAlFinal();
        return mensaje;
    }

    function bajarAlFinal() {
        cuerpo.scrollTop = cuerpo.scrollHeight;
    }

    function bloquearEnvio(bloqueado) {
        entrada.disabled = bloqueado;
        boton.disabled = bloqueado;
        // En celular no se devuelve el foco: abriría el teclado de nuevo y la pantalla saltaría
        if (!bloqueado && widget.open && !movil.matches) {
            entrada.focus();
        }
    }

    async function pedirRespuesta(texto) {
        const respuesta = await fetch(URL_CHAT, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ mensaje: texto, historial: historial }),
        });
        const datos = await respuesta.json();
        if (!respuesta.ok || !datos.respuesta) {
            throw new Error(datos.error || ERROR_CONEXION);
        }
        return datos.respuesta;
    }

    let historial = leerHistorial();
    historial.forEach(function (turno) {
        agregarMensaje(turno.content, turno.role === 'user' ? 'user' : 'bot');
    });

    formulario.addEventListener('submit', async function (evento) {
        evento.preventDefault();
        const texto = entrada.value.trim();
        if (!texto) {
            return;
        }

        entrada.value = '';
        agregarMensaje(texto, 'user');
        const escribiendo = agregarMensaje('Escribiendo...', 'bot escribiendo');
        bloquearEnvio(true);

        try {
            const respuesta = await pedirRespuesta(texto);
            escribiendo.remove();
            agregarMensaje(respuesta, 'bot');
            historial = historial.concat(
                { role: 'user', content: texto },
                { role: 'assistant', content: respuesta }
            ).slice(-MAX_TURNOS);
            guardarHistorial();
        } catch (error) {
            escribiendo.remove();
            const mensaje = error instanceof SyntaxError || error instanceof TypeError
                ? ERROR_CONEXION
                : error.message;
            agregarMensaje(mensaje, 'bot error');
        } finally {
            bloquearEnvio(false);
        }
    });

    // Con el teclado abierto, la parte visible de la pantalla (visualViewport) es más chica que la
    // página y el navegador la desplaza. El chat toma ese alto y esa posición para seguir completo a la vista.
    const vista = window.visualViewport;

    function ajustarAPantallaVisible() {
        if (!vista || !widget.open || !movil.matches) {
            return;
        }
        widget.style.setProperty('--chat-alto', vista.height + 'px');
        widget.style.setProperty('--chat-arriba', vista.offsetTop + 'px');
        bajarAlFinal();
    }

    if (vista) {
        vista.addEventListener('resize', ajustarAPantallaVisible);
        vista.addEventListener('scroll', ajustarAPantallaVisible);
    }

    // Mientras está cerrado el panel no tiene altura, así que se ajusta al abrirlo
    widget.addEventListener('toggle', function () {
        document.documentElement.classList.toggle('chat-abierto', widget.open && movil.matches);
        if (widget.open) {
            ajustarAPantallaVisible();
            bajarAlFinal();
            // En celular el teclado se abre recién cuando la persona toca el campo
            if (!movil.matches) {
                entrada.focus();
            }
        }
    });
})();
