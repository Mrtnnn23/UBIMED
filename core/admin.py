
from django.contrib import admin
from .forms import MedicamentoAdminForm

from .models import (
    Farmacia,
    Sucursal,
    Medicamento,
    Disponibilidad,
    Favorito,
    OfertaOnline,
)


# ADMINISTRACIÓN DE FARMACIAS
@admin.register(Farmacia)
class FarmaciaAdmin(admin.ModelAdmin):
    list_display = [
        "nombre",
    ]

    search_fields = [
        "nombre",
    ]


# ADMINISTRACIÓN DE SUCURSALES
@admin.register(Sucursal)
class SucursalAdmin(admin.ModelAdmin):
    list_display = [
        "nombre",
        "farmacia",
        "comuna",
        "direccion",
    ]

    list_filter = [
        "farmacia",
    ]

    search_fields = [
        "nombre",
        "direccion",
    ]


# ADMINISTRACIÓN DE MEDICAMENTOS
@admin.register(Medicamento)
class MedicamentoAdmin(admin.ModelAdmin):
    form = MedicamentoAdminForm
    list_display = [
        "nombre",
        "concentracion",
        "laboratorio",
        "requiere_receta",
        "imagen",
    ]

    search_fields = [
        "nombre",
        "laboratorio",
    ]


# ADMINISTRACIÓN DE DISPONIBILIDAD
@admin.register(Disponibilidad)
class DisponibilidadAdmin(admin.ModelAdmin):
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields["precio"].help_text = (
            "Precio simulado del producto en toda la cadena. Al editarlo se actualizan "
            "sus sucursales; el stock se mantiene independiente. Una sucursal nueva "
            "hereda el precio existente de su cadena."
        )
        return form

    list_display = [
        "medicamento",
        "sucursal",
        "precio",
        "en_stock",
        "actualizado",
    ]

    list_filter = [
        "en_stock",
        "sucursal__farmacia",
    ]

    search_fields = [
        "medicamento__nombre",
    ]


# ADMINISTRACIÓN DE FAVORITOS
admin.site.register(Favorito)


@admin.register(OfertaOnline)
class OfertaOnlineAdmin(admin.ModelAdmin):
    list_display = ["medicamento", "farmacia", "precio", "tipo_precio", "consultado"]
    list_filter = ["farmacia", "tipo_precio"]
    search_fields = ["medicamento__nombre", "sku_fuente"]
