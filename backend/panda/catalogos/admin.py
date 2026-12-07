from django.contrib import admin

from .models import Actividad, Alimento
from .services import invalidar_catalogo_actividades


@admin.register(Alimento)
class AlimentoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "kcal_100g", "porcion_tipica_g", "fuente", "activo")
    list_filter = ("fuente", "activo")
    search_fields = ("nombre", "nombre_normalizado", "alias")
    readonly_fields = ("nombre_normalizado", "created_at", "updated_at")
    actions = ["desactivar"]

    @admin.action(description="Desactivar (no borrar) los seleccionados")
    def desactivar(self, request, queryset):
        queryset.update(activo=False)  # RD-09: los catálogos referenciados no se borran

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Actividad)
class ActividadAdmin(admin.ModelAdmin):
    list_display = ("nombre", "codigo_compendium", "met", "intensidad", "activo")
    list_filter = ("intensidad", "activo")
    search_fields = ("nombre", "codigo_compendium")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        invalidar_catalogo_actividades()  # solo en este proceso; los demás expiran en ≤ 10 min

    def has_delete_permission(self, request, obj=None):
        return False
