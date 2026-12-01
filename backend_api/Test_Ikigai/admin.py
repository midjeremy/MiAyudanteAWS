from django.contrib import admin

from .models import IntentoTest, Pregunta, Resultado


@admin.register(Pregunta)
class PreguntaAdmin(admin.ModelAdmin):
    list_display = ('numero', 'dimension', 'area', 'enunciado')
    list_filter = ('dimension', 'area')


@admin.register(Resultado)
class ResultadoAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'puntaje_pasion', 'puntaje_vocacion', 'puntaje_profesion', 'puntaje_mision', 'creado_en')
    readonly_fields = ('creado_en',)


@admin.register(IntentoTest)
class IntentoTestAdmin(admin.ModelAdmin):
    """KPI-04: los intentos los registra la API; se consultan, no se editan."""
    list_display = ('iniciado_en', 'terminado_en', 'con_sesion')
    list_filter = ('con_sesion', ('terminado_en', admin.EmptyFieldListFilter))
    date_hierarchy = 'iniciado_en'
    readonly_fields = ('id', 'iniciado_en', 'terminado_en', 'con_sesion')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
