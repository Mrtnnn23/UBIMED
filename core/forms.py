from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Medicamento


class RegistroForm(UserCreationForm):
    email = forms.EmailField(label="Correo electrónico", max_length=254)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError(
                "Este nombre de usuario ya está registrado. Elige otro o inicia sesión."
            )
        return username

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("No se puede utilizar este correo. Usa otro o inicia sesión.")
        return email


class MedicamentoAdminForm(forms.ModelForm):
    class Meta:
        model = Medicamento
        fields = "__all__"

    def clean_imagen(self):
        image = self.cleaned_data.get("imagen")
        if image and hasattr(image, "content_type"):
            if image.size > 3 * 1024 * 1024:
                raise forms.ValidationError("La imagen debe pesar como máximo 3 MB.")
            image_format = getattr(getattr(image, "image", None), "format", None)
            if image_format not in {"PNG", "JPEG", "WEBP"}:
                raise forms.ValidationError("Usa una imagen PNG, JPEG o WebP.")
        return image
