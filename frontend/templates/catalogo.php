<?php
// Convierte las ofertas que entrega la API de Django en los datos que usan las vistas.

const TAMANO_PAGINA = 20;

function formatear_clp($monto): string {
    return '$' . number_format((int) round((float) $monto), 0, ',', '.');
}

// Normaliza periodos monetarios (ej. "ANUAL" -> "anual", "unica" -> "única")
function normalizar_periodo(?string $periodo): string {
    $p = mb_strtolower(trim((string) $periodo), 'UTF-8');
    return ($p === 'unica') ? 'única' : $p;
}

// Capitaliza solo la primera letra con soporte UTF-8
function capitalizar_texto(string $texto): string {
    if ($texto === '') {
        return '';
    }
    return mb_strtoupper(mb_substr($texto, 0, 1, 'UTF-8'), 'UTF-8')
        . mb_substr($texto, 1, null, 'UTF-8');
}

// Arancel comparable entre instituciones (anual cuando existe).
// Si la API lo calculó desde la cuota mensual (Duoc), se marca como referencial.
function arancel_de_oferta(array $row): array {
    $referencia = $row['arancel_referencia'] ?? null;
    if (!is_array($referencia) || !is_numeric($referencia['monto'] ?? null)) {
        return [
            'monto' => 0,
            'texto' => 'Sin información',
            'periodo' => 'arancel no publicado',
            'periodo_clave' => '',
            'etiqueta' => 'Arancel',
            'calculado' => false,
        ];
    }

    $periodo_clave = normalizar_periodo($referencia['periodo'] ?? '');
    $calculado = !empty($referencia['calculado']);
    $periodo = $periodo_clave !== '' ? 'arancel ' . $periodo_clave : 'arancel';
    if ($calculado) {
        $periodo .= ' referencial';
    }
    $etiqueta = $periodo_clave !== '' ? 'Arancel ' . capitalizar_texto($periodo_clave) : 'Arancel';
    $monto = (int) round((float) $referencia['monto']);

    return [
        'monto' => $monto,
        'texto' => formatear_clp($monto),
        'periodo' => $periodo,
        'periodo_clave' => $periodo_clave,
        'etiqueta' => $etiqueta,
        'calculado' => $calculado,
    ];
}

// Matrícula separada en monto limpio y etiqueta dinámica (evita "Matrícula Anual: $... (semestral)")
function matricula_de_oferta(array $row): array {
    $valor = $row['valor_matricula'] ?? ($row['matricula_clp'] ?? ($row['matricula'] ?? null));
    if ($valor === null || $valor === '' || !is_numeric($valor)) {
        return [
            'monto' => 0,
            'texto' => 'No informada',
            'periodo' => 'matrícula no publicada',
            'periodo_clave' => '',
            'etiqueta' => 'Matrícula',
        ];
    }

    $valor_num = (float) $valor;
    if ($valor_num === 0.0) {
        return [
            'monto' => 0,
            'texto' => '$0 (Sin costo)',
            'periodo' => 'sin costo',
            'periodo_clave' => '',
            'etiqueta' => 'Matrícula',
        ];
    }

    if ($valor_num < 0) {
        return [
            'monto' => 0,
            'texto' => 'No informada',
            'periodo' => 'matrícula no publicada',
            'periodo_clave' => '',
            'etiqueta' => 'Matrícula',
        ];
    }

    $monto = (int) round($valor_num);
    $periodo_clave = normalizar_periodo($row['matricula_periodo'] ?? '');
    $etiqueta = $periodo_clave !== '' ? 'Matrícula ' . capitalizar_texto($periodo_clave) : 'Matrícula';
    $periodo = $periodo_clave !== '' ? 'matrícula ' . $periodo_clave : 'matrícula';

    return [
        'monto' => $monto,
        'texto' => formatear_clp($monto),
        'periodo' => $periodo,
        'periodo_clave' => $periodo_clave,
        'etiqueta' => $etiqueta,
    ];
}

// Años a partir de meses, con una coma decimal (36 -> "3 años", 32 -> "2,7 años")
function anos_desde_meses(int $meses): string {
    $anos = round($meses / 12, 1);
    $texto = rtrim(rtrim(number_format($anos, 1, ',', ''), '0'), ',');
    return $texto . ($anos == 1 ? ' año' : ' años');
}

// Duración para mostrar. Usa los meses de la API (bimestres o semestres) y, si no hay,
// los semestres como antes. En una carrera con varias modalidades muestra el rango ("2,7 a 4 años").
function duracion_de_oferta(array $row): string {
    $meses = $row['duracion_meses'] ?? null;
    if (is_array($meses)) {  // vista de carreras: {'min': 32, 'max': 48}
        $minimo = (int) ($meses['min'] ?? 0);
        $maximo = (int) ($meses['max'] ?? 0);
        if ($minimo && $maximo && $minimo !== $maximo) {
            return str_replace(' años', '', anos_desde_meses($minimo)) . ' a ' . anos_desde_meses($maximo);
        }
        $meses = $minimo ?: null;
    }
    if ($meses) {
        return anos_desde_meses((int) $meses);
    }
    $semestres = (int) ($row['duracion_semestres'] ?? 0);
    return $semestres ? anos_desde_meses($semestres * 6) : 'No informada';
}

// Menciones de la carrera como lista de nombres. /api/v1/ofertas/ las entrega como textos y
// /api/v1/carreras/ como objetos {nombre, competencias}: se aceptan los dos formatos.
function menciones_de(array $row): array {
    $nombres = [];
    foreach ($row['menciones'] ?? [] as $mencion) {
        $nombre = is_array($mencion) ? ($mencion['nombre'] ?? '') : $mencion;
        if (is_string($nombre) && trim($nombre) !== '') {
            $nombres[] = trim($nombre);
        }
    }
    return $nombres;
}

// Solo enlaces http(s): evita javascript: u otros esquemas si la fuente cambiara
function url_segura($url): string {
    $url = trim((string) $url);
    return preg_match('#^https?://#i', $url) ? $url : '';
}

// Las descargas de PDF son rutas de la propia API (/api/v1/carreras/<id>/malla.pdf)
function ruta_api_segura($ruta): string {
    $ruta = trim((string) $ruta);
    return preg_match('#^/api/v1/[A-Za-z0-9/._-]+$#', $ruta) ? $ruta : '';
}

// [{etiqueta, url}] de la API; si no viene, se usa malla_url cuando no es un PDF
function mallas_digitales_de(array $row): array {
    $mallas = [];
    foreach ($row['mallas_digitales'] ?? [] as $malla) {
        $url = is_array($malla) ? url_segura($malla['url'] ?? '') : '';
        if ($url !== '') {
            $mallas[] = ['etiqueta' => (string) ($malla['etiqueta'] ?? 'Malla digital'), 'url' => $url];
        }
    }
    $principal = url_segura($row['malla_url'] ?? '');
    if (!$mallas && $principal !== '' && !preg_match('#\.pdf($|\?)#i', $principal)) {
        $mallas[] = ['etiqueta' => 'Malla digital', 'url' => $principal];
    }
    return $mallas;
}

function oferta_a_tarjeta(array $row): array {
    $institucion = $row['institucion'] ?? '';
    $inst_clave = strtolower($row['institucion_codigo'] ?? '');
    $nombre_carrera = $row['carrera'] ?? '';
    $area_clave = (stripos($nombre_carrera, 'diseño') !== false) ? 'diseno' : 'tecnologia';
    $arancel = arancel_de_oferta($row);

    return [
        "id" => $row['id'],
        "nombre" => $nombre_carrera,
        "institucion" => $institucion,
        "inst_clave" => $inst_clave,
        "logo_texto" => ($inst_clave === 'duoc') ? 'DuocUC' : 'inacap',
        "logo_clase" => ($inst_clave === 'duoc') ? 'duoc-logo' : 'square-logo',
        "categoria" => ($area_clave === 'diseno') ? 'Diseño' : 'Tecnología',
        "area_clave" => $area_clave,
        "categoria_clase" => ($area_clave === 'diseno') ? 'badge-pink' : 'badge-blue',
        "ubicacion" => $row['sede'] ?? '',
        "modalidad" => $row['modalidad'] ?? 'No informada',
        "duracion" => duracion_de_oferta($row),
        "arancel" => $arancel['texto'],
        "arancel_periodo" => $arancel['periodo'],
        "arancel_etiqueta" => $arancel['etiqueta'],
        "arancel_calculado" => $arancel['calculado'],
        "menciones" => menciones_de($row),
    ];
}

// Tarjeta de una carrera agrupada (vista "carreras"): resume todas sus sedes y jornadas
function carrera_a_tarjeta(array $row): array {
    $tarjeta = oferta_a_tarjeta([
        'id' => $row['id'],
        'institucion' => $row['institucion'] ?? '',
        'institucion_codigo' => $row['institucion_codigo'] ?? '',
        'carrera' => $row['carrera'] ?? '',
        'duracion_semestres' => $row['duracion_semestres'] ?? null,
        'duracion_meses' => $row['duracion_meses'] ?? null,
        'modalidad' => implode(' / ', $row['modalidades'] ?? []) ?: 'No informada',
        'arancel_referencia' => $row['arancel_desde'] ?? null,
        'menciones' => $row['menciones'] ?? [],
    ]);
    $total_sedes = (int) ($row['total_sedes'] ?? 0);
    $tarjeta['ubicacion'] = ($total_sedes === 1) ? ($row['sedes'][0] ?? '1 sede') : $total_sedes . ' sedes';
    if (!empty($row['arancel_desde'])) {
        $tarjeta['arancel_periodo'] = 'desde · ' . $tarjeta['arancel_periodo'];
    }
    $tarjeta['es_carrera'] = true;
    return $tarjeta;
}

// Convierte un texto con saltos de línea o un arreglo de la API en una lista limpia de ítems
function normalizar_lista_detalle($valor, array $fallback): array {
    if (is_array($valor) && !empty($valor)) {
        return array_values(array_filter(array_map('trim', $valor)));
    }
    if (is_string($valor) && trim($valor) !== '') {
        $lineas = preg_split('/\r\n|\r|\n|•/', $valor);
        $limpias = array_values(array_filter(array_map('trim', $lineas)));
        if (!empty($limpias)) {
            return $limpias;
        }
    }
    return $fallback;
}

// Transforma el detalle completo de una oferta académica para detalle.php
function oferta_a_detalle(array $row): array {
    $base = oferta_a_tarjeta($row);
    $matricula = matricula_de_oferta($row);
    $semestres = (int) ($row['duracion_semestres'] ?? 0);
    $duracion_base = duracion_de_oferta($row); // Usa duracion_meses o duracion_semestres
    $duracion_publicada = trim((string) ($row['duracion_texto'] ?? ''));

    // Formato para duración: ej. "4 años (8 Semestres)" o "2,7 años (8 bimestres)"
    if ($duracion_base !== 'No informada') {
        if ($semestres > 0) {
            $duracion_texto = $duracion_base . ' (' . $semestres . ' Semestres)';
        } elseif ($duracion_publicada !== '' && strcasecmp($duracion_publicada, $duracion_base) !== 0) {
            $duracion_texto = $duracion_base . ' (' . $duracion_publicada . ')';
        } else {
            $duracion_texto = $duracion_base;
        }
    } elseif ($duracion_publicada !== '') {
        $duracion_texto = $duracion_publicada;
    } else {
        $duracion_texto = 'No informada';
    }

    // Formato para Sede y Región
    $sede = trim($row['sede'] ?? '');
    $region = trim($row['region'] ?? '');
    if ($sede !== '' && $region !== '' && stripos($sede, $region) === false) {
        $campus_texto = 'Sede ' . $sede . ' (' . $region . ')';
    } elseif ($sede !== '') {
        $campus_texto = (stripos($sede, 'sede') === 0) ? $sede : 'Sede ' . $sede;
    } else {
        $campus_texto = 'No informado';
    }

    // Formato: modalidad y jornada
    $modalidad = trim($row['modalidad'] ?? 'No informada');
    $jornada = trim($row['jornada'] ?? ($row['tipo_jornada'] ?? ''));
    $modalidad_texto = ($jornada !== '') ? $modalidad . ' (' . $jornada . ')' : $modalidad;

    // Descripción principal (evita escribir "No informada" dentro de la oración)
    $descripcion = trim($row['descripcion'] ?? '');
    if ($descripcion === '') {
        $fragmento_duracion = ($duracion_texto !== 'No informada')
            ? " con una duración formal de {$duracion_texto},"
            : ',';
        $descripcion = "{$base['nombre']} es un programa de educación superior impartido por {$base['institucion']}{$fragmento_duracion} orientado a desarrollar competencias prácticas y tecnológicas alineadas con las demandas actuales del sector productivo.";
    }

    $objetivos = normalizar_lista_detalle(
        $row['objetivos'] ?? ($row['perfil_egreso'] ?? null),
        [
            "Formar profesionales capaces de diseñar, implementar y gestionar soluciones en el área de {$base['nombre']}.",
            "Integrar metodologías vigentes y herramientas especializadas bajo los estándares formativos de {$base['institucion']}.",
            "Desarrollar capacidad analítica y resolución de problemas aplicados a entornos reales de trabajo."
        ]
    );

    return array_merge($base, [
        'carrera_id'         => (int) ($row['carrera_id'] ?? 0),
        'descripcion'        => $descripcion,
        'objetivos'          => $objetivos,
        'objetivos_badge'    => $row['nivel'] ?? ($row['nivel_formacion'] ?? 'Perfil'),
        'matricula'          => $matricula['texto'],
        'matricula_monto'    => $matricula['monto'],
        'matricula_etiqueta' => $matricula['etiqueta'],
        'matricula_periodo'  => $matricula['periodo_clave'],
        'duracion_texto'     => $duracion_texto,
        'campus_texto'       => $campus_texto,
        'modalidad_texto'    => $modalidad_texto,
        // Malla digital en el sitio de la institución y descarga en PDF (ruta /api/v1/... servida por Nginx)
        'malla_url'          => url_segura($row['malla_url'] ?? ''),
        'malla_pdf'          => ruta_api_segura($row['malla_pdf_url'] ?? ''),
        // Botones "Ver malla …": INACAP publica a veces malla diurna y vespertina por separado
        'mallas_digitales'   => mallas_digitales_de($row),
        'url_carrera'        => url_segura($row['url_carrera'] ?? ''),
        'mallas_menciones'   => array_values(array_filter(array_map(fn($m) => is_array($m) ? [
            'nombre'    => (string) ($m['nombre'] ?? ''),
            'malla_url' => url_segura($m['malla_url'] ?? ''),
            'malla_pdf' => ruta_api_segura($m['malla_pdf_url'] ?? ''),
        ] : null, $row['mallas_menciones'] ?? []))),
        'menciones'          => menciones_de($row),
    ]);
}