
from django.conf import settings
from django.db import models, router, transaction
from django.core.validators import MinValueValidator
from django.utils import timezone
from datetime import timedelta


# MODELO DE FARMACIAS
class Farmacia(models.Model):
    nombre = models.CharField(
        max_length=100,
        unique=True
    )

    def __str__(self):
        return self.nombre


# MODELO DE SUCURSALES
class Sucursal(models.Model):
    farmacia = models.ForeignKey(
        Farmacia,
        on_delete=models.CASCADE,
        related_name="sucursales"
    )

    nombre = models.CharField(
        max_length=140
    )

    direccion = models.CharField(
        max_length=220
    )

    comuna = models.CharField(
        max_length=100,
        default="Maipú"
    )

    latitud = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True
    )

    longitud = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True
    )

    def __str__(self):
        return f"{self.farmacia} · {self.nombre}"


# MODELO DE MEDICAMENTOS
class Medicamento(models.Model):
    es_demo = models.BooleanField(default=False, verbose_name="Producto de demostración")
    principio_activo = models.CharField(max_length=150, blank=True)
    nombre = models.CharField(
        max_length=150
    )

    laboratorio = models.CharField(
        max_length=100,
        blank=True
    )

    concentracion = models.CharField(
        max_length=100,
        blank=True
    )

    presentacion = models.CharField(
        max_length=140,
        blank=True
    )

    requiere_receta = models.BooleanField(
        default=False
    )

    imagen = models.ImageField(
        upload_to="medicamentos/",
        blank=True,
        null=True,
        verbose_name="Imagen del medicamento"
    )

    def __str__(self):
        return f"{self.nombre} {self.concentracion}"

    @property
    def nombre_con_principio_activo(self):
        import unicodedata

        def normalizar(texto):
            return "".join(
                letra for letra in unicodedata.normalize("NFKD", texto.strip().casefold())
                if not unicodedata.combining(letra)
            )

        activo = self.principio_activo.strip()
        if activo and normalizar(activo) != normalizar(self.nombre):
            return f"{self.nombre} ({activo})"
        return self.nombre

    @property
    def url_imagen(self):
        if self.imagen:
            try:
                return self.imagen.url
            except Exception:
                # A storage outage must not stop the catalog or disclose credentials.
                import logging
                logging.getLogger(__name__).warning("Imagen temporalmente no disponible para medicamento %s", self.pk)
        return ""


# MODELO DE DISPONIBILIDAD
class Disponibilidad(models.Model):
    medicamento = models.ForeignKey(
        Medicamento,
        on_delete=models.CASCADE,
        related_name="disponibilidades"
    )

    sucursal = models.ForeignKey(
        Sucursal,
        on_delete=models.CASCADE,
        related_name="disponibilidades"
    )

    en_stock = models.BooleanField(
        default=True
    )

    precio = models.PositiveIntegerField()

    actualizado = models.DateTimeField(
        auto_now=True
    )

    def save(self, *args, **kwargs):
        """Comparte el precio por producto y cadena; conserva el stock por sucursal."""
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and not {"precio", "medicamento", "medicamento_id", "sucursal", "sucursal_id"}.intersection(update_fields):
            return super().save(*args, **kwargs)
        using = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        with transaction.atomic(using=using):
            farmacia_id = Sucursal.objects.using(using).values_list("farmacia_id", flat=True).get(pk=self.sucursal_id)
            # Serializa las ediciones de precios de una misma cadena en PostgreSQL.
            Farmacia.objects.using(using).select_for_update().get(pk=farmacia_id)
            otras = type(self).objects.using(using).filter(
                medicamento_id=self.medicamento_id,
                sucursal__farmacia_id=farmacia_id,
            ).exclude(pk=self.pk)
            if self._state.adding:
                # Una sucursal nueva hereda el precio que ya usa su cadena.
                precio_existente = otras.order_by("pk").values_list("precio", flat=True).first()
                if precio_existente is not None:
                    self.precio = precio_existente
            result = super().save(*args, **kwargs)
            otras.exclude(precio=self.precio).update(precio=self.precio, actualizado=timezone.now())
            return result

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["medicamento", "sucursal"],
                name="med_sucursal_unica"
            )
        ]


# MODELO DE FAVORITOS
class Favorito(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE
    )

    medicamento = models.ForeignKey(
        Medicamento,
        on_delete=models.CASCADE
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "medicamento"],
                name="favorito_unico"
            )
        ]


class OfertaOnline(models.Model):
    medicamento = models.ForeignKey(Medicamento, on_delete=models.CASCADE, related_name="ofertas_online")
    farmacia = models.ForeignKey(Farmacia, on_delete=models.CASCADE, related_name="ofertas_online")
    precio = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    tipo_precio = models.CharField(max_length=40, default="normal_publicado")
    fuente_url = models.URLField(max_length=1000)
    sku_fuente = models.CharField(max_length=80)
    consultado = models.DateTimeField()
    condiciones = models.CharField(max_length=500)
    imagen_fuente_url = models.URLField(max_length=1000, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["medicamento", "farmacia", "tipo_precio"], name="oferta_online_producto_farmacia_tipo")]

    @property
    def consulta_antigua(self):
        return self.consultado < timezone.now() - timedelta(days=7)

    def __str__(self):
        return f"{self.medicamento} · {self.farmacia} · ${self.precio}"
