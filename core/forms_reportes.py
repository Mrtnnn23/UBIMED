from django import forms
from .models import Sucursal


class ReporteForm(forms.Form):
    tipo = forms.ChoiceField(label="¿Qué problema encontraste?", choices=[
        ("precio", "Precio incorrecto"), ("stock", "Disponibilidad incorrecta"),
        ("informacion", "Información del medicamento"),
    ])
    sucursal = forms.ModelChoiceField(
        label="Sucursal (opcional)", queryset=Sucursal.objects.none(),
        required=False, empty_label="No corresponde a una sucursal",
    )
    descripcion = forms.CharField(
        label="Describe el problema", min_length=10, max_length=1000,
        widget=forms.Textarea(attrs={"rows": 5, "maxlength": 1000}),
    )

    def __init__(self, *args, medicamento, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sucursal"].queryset = Sucursal.objects.filter(
            disponibilidades__medicamento=medicamento,
        ).select_related("farmacia").distinct().order_by("farmacia__nombre", "nombre")
