"""Reportes en MongoDB Atlas. El catálogo y las cuentas permanecen en PostgreSQL."""
from datetime import datetime, timezone
from functools import lru_cache
from uuid import uuid4

from django.conf import settings
from pymongo import MongoClient, DESCENDING
from pymongo.errors import PyMongoError


class ReportesNoDisponibles(Exception):
    pass


@lru_cache(maxsize=1)
def _cliente(uri):
    return MongoClient(uri, serverSelectionTimeoutMS=3000,
                       connectTimeoutMS=3000, socketTimeoutMS=5000,
                       maxPoolSize=5, maxIdleTimeMS=60000, tz_aware=True)


def _coleccion():
    uri = settings.MONGODB_URI
    if not uri:
        raise ReportesNoDisponibles()
    return _cliente(uri)[settings.MONGODB_DB_NAME]["reportes"]


def crear_reporte(medicamento, tipo, descripcion, sucursal=None):
    documento = {
        "_id": str(uuid4()),
        "medicamento": {"id": medicamento.pk, "nombre": medicamento.nombre,
                        "concentracion": medicamento.concentracion,
                        "presentacion": medicamento.presentacion},
        "tipo": tipo,
        "descripcion": descripcion,
        "estado": "pendiente",
        "creado_en": datetime.now(timezone.utc),
    }
    if sucursal:
        documento["sucursal"] = {
            "id": sucursal.pk, "nombre": sucursal.nombre,
            "cadena": sucursal.farmacia.nombre, "comuna": sucursal.comuna,
        }
    try:
        _coleccion().insert_one(documento)
    except (PyMongoError, ValueError):
        raise ReportesNoDisponibles() from None
    return documento["_id"]


def listar_reportes():
    try:
        return list(_coleccion().find({}).sort("creado_en", DESCENDING).limit(100))
    except (PyMongoError, ValueError):
        raise ReportesNoDisponibles() from None


def revisar_reporte(identificador):
    try:
        resultado = _coleccion().update_one(
            {"_id": str(identificador), "estado": "pendiente"},
            {"$set": {"estado": "revisado", "revisado_en": datetime.now(timezone.utc)}},
        )
    except (PyMongoError, ValueError):
        raise ReportesNoDisponibles() from None
    return resultado.modified_count == 1
