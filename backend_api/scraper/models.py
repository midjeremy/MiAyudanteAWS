from django.db import models

# --- MODELOS PRINCIPALES DE LA ARQUITECTURA (Scraping y Catálogo) ---

class Institucion(models.Model):
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    sitio_web = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = 'institución'
        verbose_name_plural = 'instituciones'

    def __str__(self):
        return self.nombre

class LoteScrapingS3(models.Model):
    institucion = models.ForeignKey(Institucion, on_delete=models.CASCADE)
    s3_url_json_raw = models.TextField(blank=True, null=True)
    fecha_extraccion = models.DateTimeField(auto_now_add=True)
    total_registros = models.IntegerField(default=0)
    estado_etl = models.CharField(max_length=30, default='PENDIENTE')
    total_ofertas = models.IntegerField(default=0)
    errores = models.IntegerField(default=0)
    tasa_exito = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    detalle_errores = models.TextField(blank=True, default='')
    # KPI-01 / CP-12 (ID 54): inventario de referencia leído del índice del portal en cada lote completo
    # (INACAP: enlaces de portal.inacap.cl/carreras; Duoc UC: carreras del sitemap de duoc.cl).
    # cobertura = carreras del inventario cargadas con al menos una oferta / n_ref.
    n_ref = models.IntegerField('N_ref', blank=True, null=True)
    fuente_n_ref = models.CharField('fuente del N_ref', max_length=200, blank=True, default='')
    carreras_cargadas = models.IntegerField(blank=True, null=True)
    cobertura = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True)
    faltantes = models.TextField('carreras del inventario no cargadas', blank=True, default='')

    class Meta:
        verbose_name = 'lote del ETL'
        verbose_name_plural = 'lotes del ETL'

    def __str__(self):
        return f"Lote {self.id} - {self.institucion.nombre}"

class Carrera(models.Model):
    institucion = models.ForeignKey(Institucion, on_delete=models.CASCADE, null=True, blank=True)
    nombre_carrera = models.CharField(max_length=200)
    nivel_formacion = models.CharField(max_length=50, blank=True, null=True)
    duracion_semestres = models.IntegerField(blank=True, null=True)  # solo si se publica en semestres
    duracion_texto = models.CharField(max_length=200, blank=True, default='')  # tal como la publica la institución
    titulo_otorgado = models.CharField(max_length=255, blank=True, null=True)
    # Clave en S3 de la malla en PDF que se ofrece para descargar (INACAP: el PDF publicado; Duoc UC: generado)
    s3_url_malla_pdf = models.TextField(blank=True, null=True)
    # Respaldo de la malla en HTML (Duoc UC la publica como página web, no como PDF)
    s3_malla_html = models.TextField(blank=True, default='')
    # Malla digital en el sitio de la institución (la principal, o la única)
    url_malla = models.URLField(max_length=500, blank=True, null=True)
    # Todas las mallas digitales tal como se publican: INACAP separa a veces 'Malla diurna' y 'Malla vespertina'.
    # [{'etiqueta': 'Malla diurna', 'url': 'https://siga.inacap.cl/…'}]
    mallas_digitales = models.JSONField(default=list, blank=True)
    # PDF de la malla en el sitio de la institución (INACAP lo publica; Duoc UC no)
    url_malla_pdf = models.URLField(max_length=500, blank=True, null=True)
    # Página de la carrera en el sitio de la institución
    url_carrera = models.URLField(max_length=500, blank=True, default='')
    # Agrupación tal como la publica la institución (INACAP: área; Duoc UC: escuela)
    area_institucion = models.CharField(max_length=100, blank=True, default='')
    # Área común con el test Ikigai (tecnologia, salud, economia, ...); vacío si no se pudo determinar
    area_estudio = models.CharField(max_length=20, blank=True, default='', db_index=True)
    # Nombre sin la mención: 'Ingeniería en Administración Mención Finanzas' -> 'Ingeniería en Administración'.
    # Agrupa las carreras que la institución publica por separado, una por mención, con sus propias sedes y aranceles.
    nombre_base = models.CharField(max_length=200, blank=True, default='', db_index=True)

    class Meta:
        verbose_name = 'carrera'
        verbose_name_plural = 'carreras'

    def __str__(self):
        return self.nombre_carrera


class Mencion(models.Model):
    """Mención o especialización de una carrera, tal como la publica la institución.

    Una carrera puede tener varias (Duoc UC: Gastronomía Internacional ofrece 'Cocina de Alta Gama' y 'Alta
    Pastelería y Repostería' con las mismas sedes y aranceles). Cuando cada mención tiene su propia página, sedes y
    aranceles, la institución la publica como otra carrera: se guarda como carrera aparte, con su mención, y
    Carrera.nombre_base las agrupa.
    """
    carrera = models.ForeignKey(Carrera, on_delete=models.CASCADE, related_name='menciones')
    nombre = models.CharField(max_length=150)
    competencias = models.TextField(blank=True, default='', help_text='Competencias de la mención, una por línea')
    # Malla propia de la mención (Ingeniería en Informática publica una por mención); vacía si la carrera tiene una sola
    url_malla = models.URLField(max_length=500, blank=True, null=True)
    s3_malla_pdf = models.TextField(blank=True, default='', help_text='Clave en S3 de la malla de la mención en PDF')

    class Meta:
        verbose_name = 'mención'
        verbose_name_plural = 'menciones'
        ordering = ['carrera_id', 'nombre']
        constraints = [models.UniqueConstraint(fields=['carrera', 'nombre'], name='mencion_unica_por_carrera')]

    def __str__(self):
        return f'{self.carrera} - Mención {self.nombre}'

class Sede(models.Model):
    institucion = models.ForeignKey(Institucion, on_delete=models.CASCADE, null=True, blank=True)
    nombre_sede = models.CharField(max_length=150)
    region = models.CharField(max_length=100, blank=True, null=True)
    direccion = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = 'sede'
        verbose_name_plural = 'sedes'

    def __str__(self):
        return self.nombre_sede

class Jornada(models.Model):
    tipo_jornada = models.CharField(max_length=50) # Ej: Diurna, Vespertina
    modalidad = models.CharField(max_length=50, blank=True, null=True) # Ej: Presencial, Online

    class Meta:
        verbose_name = 'jornada'
        verbose_name_plural = 'jornadas'

    def __str__(self):
        return self.tipo_jornada

class OfertaAcademica(models.Model):
    institucion = models.ForeignKey(Institucion, on_delete=models.CASCADE)
    carrera = models.ForeignKey(Carrera, on_delete=models.CASCADE)
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE)
    jornada = models.ForeignKey(Jornada, on_delete=models.CASCADE)
    lote_scraping = models.ForeignKey(LoteScrapingS3, on_delete=models.SET_NULL, null=True, blank=True)
    
    arancel_anual_clp = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    arancel_mensual_clp = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    arancel_semestral_clp = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    matricula_clp = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True)
    # Período de la matrícula publicada ('semestral' o 'anual'); vacío si la fuente no lo indica
    matricula_periodo = models.CharField(max_length=10, blank=True, default='')
    # True si el arancel semestral/anual se calculó desde la cuota mensual publicada (valor referencial)
    aranceles_calculados = models.BooleanField(default=False)
    # Duración de esta modalidad: una misma carrera puede durar 8 semestres presencial y 16 bimestres online
    duracion_texto = models.CharField(max_length=60, blank=True, default='')
    duracion_meses = models.PositiveSmallIntegerField(blank=True, null=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'oferta académica'
        verbose_name_plural = 'ofertas académicas'

    def __str__(self):
        return f"{self.carrera} - {self.sede} ({self.jornada})"
