
from django.urls import path
from django.contrib.auth import views as auth_views

from . import views
from . import views_reportes


# RUTAS DE UBIMED
urlpatterns = [
    path("medicamentos/<int:pk>/reportar/", views_reportes.reportar_problema, name="reportar_problema"),
    path("reportes/", views_reportes.panel_reportes, name="panel_reportes"),
    path("reportes/<uuid:identificador>/revisar/", views_reportes.revisar_reporte, name="revisar_reporte"),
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
