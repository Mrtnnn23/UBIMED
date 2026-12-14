
from django.urls import path
from django.contrib.auth import views as auth_views

from . import views


# RUTAS DE UBIMED
urlpatterns = [
    path("direcciones/", views.geocodificar_direccion, name="geocodificar_direccion"),

    # PÁGINA DE INICIO
    path(
        "",
        views.inicio,
        name="inicio"
    ),

    # CATÁLOGO DE MEDICAMENTOS
    path(
        "medicamentos/",
        views.catalogo,
        name="catalogo"
    ),

    # FARMACIAS Y SUCURSALES
    path(
        "farmacias/",
        views.farmacias,
        name="farmacias"
    ),

    # MEDICAMENTOS FAVORITOS
    path(
        "favoritos/",
        views.favoritos,
        name="favoritos"
    ),

    # AGREGAR O QUITAR FAVORITOS
    path(
        "favoritos/<int:pk>/",
        views.alternar_favorito,
        name="alternar_favorito"
    ),

    # INICIAR SESIÓN
    path(
        "ingresar/",
        auth_views.LoginView.as_view(
            template_name="core/login.html"
        ),
        name="login"
    ),

    # CERRAR SESIÓN
    path(
        "salir/",
        auth_views.LogoutView.as_view(),
        name="logout"
    ),

    # REGISTRAR NUEVOS USUARIOS
    path(
        "registro/",
        views.registro,
        name="registro"
    ),

]
