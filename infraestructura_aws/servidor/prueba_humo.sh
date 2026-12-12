#!/usr/bin/env bash
# Prueba de humo tras un despliegue (control de cambios, paso 6): comprueba que el sitio responde de punta a punta
# antes de dar el despliegue por bueno. El deploy la ejecuta en la EC2 y, si falla, vuelve al commit anterior.
#
# Uso: prueba_humo.sh [DOMINIO]
#   Con DOMINIO revisa el sitio por HTTPS (resolviendo el dominio a 127.0.0.1, sin depender del DNS) y que HTTP
#   redirija a HTTPS con HSTS. Sin DOMINIO revisa el sitio por HTTP en 127.0.0.1.
set -u

DOMINIO="${1:-}"
FALLOS=0

ok()    { echo "  OK    $1"; }
falla() { echo "  FALLA $1"; FALLOS=$((FALLOS + 1)); }

# Gunicorn tarda unos segundos en levantar los workers después del restart
esperar_django() {
    for intento in $(seq 1 15); do
        if curl -fsS -m 10 -o /dev/null http://127.0.0.1:8000/health/deep; then
            return 0
        fi
        sleep 2
    done
    return 1
}

# revisar NOMBRE URL [TEXTO_ESPERADO] [opciones extra de curl...]
revisar() {
    local nombre="$1" url="$2" texto="${3:-}"
    shift 3 2>/dev/null || shift $#
    local cuerpo
    if ! cuerpo=$(curl -fsS -m 20 "$@" "$url"); then
        falla "$nombre ($url no responde 2xx)"
        return
    fi
    if [ -n "$texto" ] && ! printf '%s' "$cuerpo" | grep -q "$texto"; then
        falla "$nombre (la respuesta no contiene «$texto»)"
        return
    fi
    ok "$nombre"
}

echo "Prueba de humo del despliegue"
if esperar_django; then
    ok "Django /health/deep (Gunicorn y PostgreSQL)"
else
    falla "Django /health/deep no responde en 127.0.0.1:8000"
fi

if [ -n "$DOMINIO" ]; then
    BASE="https://$DOMINIO"
    RESOLVER=(--resolve "$DOMINIO:443:127.0.0.1")
    revisar "Inicio (PHP)" "$BASE/templates/index.php" "Mi Ayudante" "${RESOLVER[@]}"
    revisar "Buscador de carreras (PHP + API)" "$BASE/templates/carreras.php" "encontradas" "${RESOLVER[@]}"
    revisar "API de filtros" "$BASE/api/v1/filtros/" "instituciones" "${RESOLVER[@]}"
    CABECERAS=$(curl -sS -m 20 -o /dev/null -D - "${RESOLVER[@]}" "$BASE/templates/index.php" | tr -d '\r')
    if printf '%s' "$CABECERAS" | grep -qi '^strict-transport-security:'; then ok "Cabecera HSTS"; else falla "Falta la cabecera HSTS"; fi
    if printf '%s' "$CABECERAS" | grep -qi '^content-security-policy:'; then ok "Cabecera CSP"; else falla "Falta la cabecera CSP"; fi
    CODIGO=$(curl -sS -m 20 -o /dev/null -w '%{http_code}' -H "Host: $DOMINIO" http://127.0.0.1/templates/index.php)
    if [ "$CODIGO" = "301" ]; then ok "HTTP redirige a HTTPS (301)"; else falla "HTTP respondió $CODIGO en vez de 301"; fi
else
    BASE="http://127.0.0.1"
    revisar "Inicio (PHP)" "$BASE/templates/index.php" "Mi Ayudante"
    revisar "Buscador de carreras (PHP + API)" "$BASE/templates/carreras.php" "encontradas"
    revisar "API de filtros" "$BASE/api/v1/filtros/" "instituciones"
fi

if [ "$FALLOS" -gt 0 ]; then
    echo "Prueba de humo: $FALLOS comprobación(es) fallida(s)"
    exit 1
fi
echo "Prueba de humo: todo OK"
