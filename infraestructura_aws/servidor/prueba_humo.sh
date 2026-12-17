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

# Comparador: agregar una oferta guarda la sesión y redirige (302); luego la página carga con esa sesión.
# Detecta, por ejemplo, una extensión de PHP que falte (mbstring) y deje el comparador en error 500.
revisar_comparador() {
    local base="$1"
    shift
    local galleta
    galleta=$(mktemp)
    local codigo_agregar codigo_ver
    codigo_agregar=$(curl -sS -m 20 -o /dev/null -w '%{http_code}' -c "$galleta" -b "$galleta" "$@" "$base/templates/comparar.php?agregar=1")
    codigo_ver=$(curl -sS -m 20 -o /dev/null -w '%{http_code}' -c "$galleta" -b "$galleta" "$@" "$base/templates/comparar.php")
    rm -f "$galleta"
    if [ "$codigo_agregar" = "302" ] && [ "$codigo_ver" = "200" ]; then
        ok "Comparador (agregar y ver)"
    else
        falla "Comparador: agregar respondió $codigo_agregar y ver respondió $codigo_ver (se esperaba 302 y 200)"
    fi
}

# Páginas de error: una dirección inexistente responde 404 con la página del sitio, no la de Nginx
revisar_pagina_error() {
    local base="$1"
    shift
    local codigo cuerpo
    cuerpo=$(curl -sS -m 20 -w '##%{http_code}' "$@" "$base/templates/no-existe-prueba-humo.php")
    codigo="${cuerpo##*##}"
    if [[ "$codigo" = "404" ]] && printf '%s' "$cuerpo" | grep -q "No encontramos esta página"; then
        ok "Página de error 404 del sitio"
    else
        falla "Página de error: respondió $codigo sin la página del sitio (se esperaba 404 con «No encontramos esta página»)"
    fi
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
    revisar_comparador "$BASE" "${RESOLVER[@]}"
    revisar_pagina_error "$BASE" "${RESOLVER[@]}"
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
    revisar_comparador "$BASE"
    revisar_pagina_error "$BASE"
fi

if [ "$FALLOS" -gt 0 ]; then
    echo "Prueba de humo: $FALLOS comprobación(es) fallida(s)"
    exit 1
fi
echo "Prueba de humo: todo OK"
