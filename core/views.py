
from math import radians, sin, cos, sqrt, atan2

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import login, get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q, Prefetch
from django.conf import settings
from django.views.decorators.http import require_POST, require_GET
from django.http import JsonResponse
from django.core.cache import cache
from django.views.decorators.cache import never_cache
import hashlib
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import RegistroForm
from .geocoding import buscar_direccion, GeocodingUnavailable

from .models import Medicamento, Farmacia, Sucursal, Disponibilidad, Favorito, OfertaOnline


# ==================================================
# CÁLCULO DE DISTANCIA ENTRE UBICACIONES
# ==================================================

def calcularDistancia(lat1, lon1, lat2, lon2):
    radioTierra = 6371.0

    diferenciaLat = radians(lat2 - lat1)
    diferenciaLon = radians(lon2 - lon1)

    a = (
        sin(diferenciaLat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(diferenciaLon / 2) ** 2
    )

    c = 2 * atan2(sqrt(a), sqrt(max(0, 1 - a)))

    return radioTierra * c


# ==================================================
# PÁGINA DE INICIO
# ==================================================

def inicio(request):
    return render(
        request,
        "core/inicio.html",
        {
            "total_medicamentos": Medicamento.objects.count(),
            "total_sucursales": Sucursal.objects.count(),
            "farmacias": Farmacia.objects.all(),
        },
    )


@never_cache
@require_GET
def geocodificar_direccion(request):
    query = " ".join(request.GET.get("q", "").split())
    if not 5 <= len(query) <= 250:
        return JsonResponse({"error": "Escribe una dirección con su comuna y ciudad (5 a 250 caracteres)."}, status=400)
    key = "busqueda_direccion:" + hashlib.sha256(request.META.get("REMOTE_ADDR", "").encode()).hexdigest()
    if not cache.add(key, True, 2):
        return JsonResponse({"error": "Espera unos segundos antes de volver a buscar."}, status=429)
    try:
        return JsonResponse({"resultados": buscar_direccion(query)})
    except GeocodingUnavailable:
        return JsonResponse({"error": "El buscador de direcciones no está disponible. Inténtalo de nuevo o usa la ubicación del dispositivo."}, status=503)


# ==================================================
# CATÁLOGO DE MEDICAMENTOS
# ==================================================

def catalogo(request):
    simulado = getattr(settings, "CATALOGO_SIMULADO", False)
    q = request.GET.get("q", "").strip()[:100]
    farmacia = request.GET.get("farmacia", "")[:10]
    stock = request.GET.get("stock") == "1"
    orden = request.GET.get("orden", "precio")
    datos = request.GET.get("datos", "real")
    if datos not in {"real", "demo", "todos"}:
        datos = "real"
    if simulado:
        datos = "demo"
    if request.GET.get("buscar") == "1" and not q:
        messages.warning(request, "Ingresa el nombre de un medicamento para buscar.")

    latitudUsuario = None
    longitudUsuario = None

    try:
        latitudTexto = request.GET.get("lat", "")
        longitudTexto = request.GET.get("lon", "")

        if latitudTexto and longitudTexto:
            latitud = float(latitudTexto)
            longitud = float(longitudTexto)

            if -90 <= latitud <= 90 and -180 <= longitud <= 180:
                latitudUsuario = latitud
                longitudUsuario = longitud

    except (ValueError, TypeError):
        pass

    ubicacionDisponible = (
        latitudUsuario is not None
        and longitudUsuario is not None
    )
    origen_manual = request.GET.get("origen", "").strip()[:250] if ubicacionDisponible else ""

    ofertas = Disponibilidad.objects.select_related(
        "sucursal",
        "sucursal__farmacia"
    ).all()
    online = OfertaOnline.objects.select_related("farmacia").order_by("precio", "farmacia__nombre")
    if simulado:
        online = online.none()

    if farmacia.isdigit():
        ofertas = ofertas.filter(
            sucursal__farmacia_id=int(farmacia)
        )
        online = online.filter(farmacia_id=int(farmacia))

    if stock:
        ofertas = ofertas.filter(en_stock=True)
        # An online price does not establish stock at any physical branch.
        online = online.none()

    medicamentos = Medicamento.objects.all()
    if not simulado and datos != "todos":
        medicamentos = medicamentos.filter(es_demo=(datos == "demo"))

    if q:
        medicamentos = medicamentos.filter(
            Q(nombre__icontains=q)
            | Q(concentracion__icontains=q)
            | Q(laboratorio__icontains=q)
            | Q(principio_activo__icontains=q)
        )

    if farmacia.isdigit() or stock:
        medicamentos = medicamentos.filter(
            Q(disponibilidades__in=ofertas) | Q(ofertas_online__in=online)
        ).distinct()

    medicamentos = list(medicamentos.prefetch_related(
        Prefetch("disponibilidades", queryset=ofertas.order_by("precio", "sucursal__farmacia__nombre"), to_attr="ofertas"),
        Prefetch("ofertas_online", queryset=online, to_attr="precios_online"),
    ))

    sucursales_por_farmacia = {}
    for sucursal in Sucursal.objects.filter(
        latitud__isnull=False, longitud__isnull=False,
        latitud__gte=-90, latitud__lte=90, longitud__gte=-180, longitud__lte=180,
    ).order_by("farmacia_id", "nombre", "pk"):
        sucursales_por_farmacia.setdefault(sucursal.farmacia_id, []).append(sucursal)

    for med in medicamentos:
        for precio_web in med.precios_online:
            sucursales = sucursales_por_farmacia.get(precio_web.farmacia_id, [])
            precio_web.sucursal_ruta = None
            precio_web.distancia_ruta = None
            if sucursales and ubicacionDisponible:
                sucursal = min(sucursales, key=lambda suc: calcularDistancia(
                    latitudUsuario, longitudUsuario, float(suc.latitud), float(suc.longitud)
                ))
                precio_web.sucursal_ruta = sucursal
                precio_web.distancia_ruta = calcularDistancia(
                    latitudUsuario, longitudUsuario, float(sucursal.latitud), float(sucursal.longitud)
                )
            elif sucursales:
                precio_web.sucursal_ruta = sucursales[0]

    for med in medicamentos:
        precios = [oferta.precio for oferta in med.ofertas] + [oferta.precio for oferta in med.precios_online]
        med.precio_comparacion = min(precios) if precios else None

        for oferta in med.ofertas:
            oferta.distancia = None
            sucursal = oferta.sucursal

            if (
                ubicacionDisponible
                and sucursal.latitud is not None
                and sucursal.longitud is not None
            ):
                oferta.distancia = calcularDistancia(
                    latitudUsuario,
                    longitudUsuario,
                    float(sucursal.latitud),
                    float(sucursal.longitud)
                )

        if orden == "distancia" and ubicacionDisponible:
            med.ofertas.sort(
                key=lambda oferta: (
                    oferta.distancia is None,
                    oferta.distancia
                    if oferta.distancia is not None
                    else float("inf"),
                    not oferta.en_stock,
                    oferta.precio,
                    oferta.pk,
                )
            )

    if orden == "nombre":
        medicamentos.sort(key=lambda med: med.nombre.casefold())
    elif orden == "distancia" and ubicacionDisponible:
        def menor_distancia(med):
            distancias = [oferta.distancia for oferta in med.ofertas if oferta.distancia is not None]
            distancias += [precio.distancia_ruta for precio in med.precios_online if precio.distancia_ruta is not None]
            return min(distancias) if distancias else float("inf")
        medicamentos.sort(key=lambda med: (menor_distancia(med), med.nombre.casefold()))
    elif orden != "distancia":
        medicamentos.sort(key=lambda med: (
            med.precio_comparacion is None,
            (-med.precio_comparacion if orden == "precio_desc" else med.precio_comparacion) if med.precio_comparacion is not None else 0,
            med.nombre.casefold(),
        ))
    fav_ids = (
        set(
            Favorito.objects.filter(
                usuario=request.user
            ).values_list(
                "medicamento_id",
                flat=True
            )
        )
        if request.user.is_authenticated
        else set()
    )

    for med in medicamentos:
        med.es_favorito = med.pk in fav_ids

    return render(
        request,
        "core/catalogo.html",
        {
            "medicamentos": medicamentos,
            "farmacias": Farmacia.objects.all(),
            "q": q,
            "farmacia_sel": farmacia,
            "stock": stock,
            "orden": orden,
            "datos": datos,
            "catalogo_simulado": simulado,
            "latitudUsuario": latitudUsuario,
            "longitudUsuario": longitudUsuario,
            "origen_manual": origen_manual,
            "busqueda_direccion": True,
        },
    )


# ==================================================
# FARMACIAS Y SUCURSALES
# ==================================================

def farmacias(request):
    return render(
        request,
        "core/farmacias.html",
        {
            "farmacias": Farmacia.objects.prefetch_related(
                "sucursales"
            ).all()
        },
    )


# ==================================================
# MEDICAMENTOS FAVORITOS
# ==================================================

@login_required
def favoritos(request):
    ids = Favorito.objects.filter(
        usuario=request.user
    ).values_list(
        "medicamento_id",
        flat=True
    )

    return render(
        request,
        "core/favoritos.html",
        {
            "medicamentos": Medicamento.objects.filter(
                id__in=ids
            )
        },
    )


# ==================================================
# AGREGAR O QUITAR FAVORITOS
# ==================================================

@login_required
@require_POST
def alternar_favorito(request, pk):
    med = get_object_or_404(Medicamento, pk=pk)

    fav, created = Favorito.objects.get_or_create(
        usuario=request.user,
        medicamento=med
    )

    if not created:
        fav.delete()

    siguiente = request.POST.get("siguiente", "")
    if not url_has_allowed_host_and_scheme(
        siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        siguiente = "catalogo"
    return redirect(siguiente or "catalogo")


# ==================================================
# REGISTRO DE NUEVOS USUARIOS
# ==================================================

def registro(request):

    # Si ya inició sesión, lo enviamos a favoritos.
    if request.user.is_authenticated:
        return redirect("favoritos")

    if request.method == "POST":
        formulario = RegistroForm(request.POST)

        if formulario.is_valid():

            username = formulario.cleaned_data["username"]
            email = formulario.cleaned_data["email"]
            try:
                # A concurrent registration can claim the name after validation.
                # The savepoint leaves the connection usable after a conflict.
                with transaction.atomic():
                    usuario = formulario.save()
            except IntegrityError:
                usuarios = get_user_model().objects
                conflicto = False
                if usuarios.filter(username__iexact=username).exists():
                    formulario.add_error("username", "Este nombre de usuario ya está registrado. Elige otro o inicia sesión.")
                    conflicto = True
                if usuarios.filter(email__iexact=email).exists():
                    formulario.add_error("email", "No se puede utilizar este correo. Usa otro o inicia sesión.")
                    conflicto = True
                if not conflicto:
                    raise
            else:
                login(request, usuario)
                return redirect("favoritos")

    else:
        formulario = RegistroForm()

    return render(
        request,
        "core/registro.html",
        {
            "formulario": formulario
        }
    )
