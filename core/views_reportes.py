from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from . import reportes
from .forms_reportes import ReporteForm
from .models import Medicamento


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def reportar_problema(request, pk):
    medicamento = get_object_or_404(Medicamento, pk=pk)
    formulario = ReporteForm(request.POST if request.method == "POST" else None,
                             medicamento=medicamento)
    estado = 200
    if request.method == "POST" and formulario.is_valid():
        try:
            reportes.crear_reporte(medicamento, **formulario.cleaned_data)
        except reportes.ReportesNoDisponibles:
            formulario.add_error(None, "No pudimos guardar el reporte. Inténtalo más tarde; tu descripción sigue en el formulario.")
            estado = 503
        else:
            messages.success(request, "Reporte recibido. Será revisado por el administrador.")
            return redirect("catalogo")
    return render(request, "core/reportar_problema.html", {
        "formulario": formulario, "medicamento": medicamento,
    }, status=estado)


@login_required
@never_cache
@require_http_methods(["GET"])
def panel_reportes(request):
    if not request.user.is_staff:
        raise PermissionDenied
    error = False
    try:
        documentos = reportes.listar_reportes()
    except reportes.ReportesNoDisponibles:
        documentos, error = [], True
    # Django no permite acceder a claves que empiezan con guion bajo en plantillas.
    for documento in documentos:
        documento["id_reporte"] = documento["_id"]
    return render(request, "core/panel_reportes.html", {
        "reportes": documentos, "error_conexion": error,
    }, status=503 if error else 200)


@login_required
@never_cache
@require_POST
def revisar_reporte(request, identificador):
    if not request.user.is_staff:
        raise PermissionDenied
    try:
        actualizado = reportes.revisar_reporte(identificador)
    except reportes.ReportesNoDisponibles:
        messages.error(request, "No pudimos actualizar el reporte. Inténtalo más tarde.")
    else:
        if actualizado:
            messages.success(request, "Reporte marcado como revisado.")
        else:
            messages.info(request, "El reporte ya estaba revisado o no existe.")
    return redirect("panel_reportes")
