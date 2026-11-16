from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from core.models import Farmacia,Sucursal,Medicamento,Disponibilidad
class Command(BaseCommand):
 help='Carga información ficticia para demostrar el funcionamiento (NO precios ni stock reales)'
 def handle(self,*args,**kwargs):
  if not getattr(settings,'ALLOW_DEMO_DATA',False):
   raise CommandError('Carga de datos ficticios bloqueada. Usar solamente --settings=config.settings_demo para una demostracion local aislada.')
  nombres=['Cruz Verde','Salcobrand','Farmacias Ahumada','Farmacias del Dr. Simi','Redfarma']
  anterior=Farmacia.objects.filter(nombre='Farmacia Popular (demo)').first()
  if anterior and not Farmacia.objects.filter(nombre='Redfarma').exists():
   anterior.nombre='Redfarma'
   anterior.save(update_fields=['nombre'])
  farmacias=[Farmacia.objects.get_or_create(nombre=n)[0] for n in nombres]
  for f in farmacias:
   Sucursal.objects.get_or_create(farmacia=f,nombre='Sucursal de demostración',defaults={'direccion':'Dirección ficticia — configurar sucursal real','comuna':'Maipú'})
  datos=[('Paracetamol','500 mg','16 comprimidos'),('Ibuprofeno','400 mg','20 comprimidos'),('Loratadina','10 mg','10 comprimidos'),('Cetirizina','10 mg','10 comprimidos'),('Losartán','50 mg','30 comprimidos'),('Omeprazol','20 mg','14 cápsulas')]
  for i,(nombre,dosis,pres) in enumerate(datos):
   med,_=Medicamento.objects.get_or_create(nombre=nombre,concentracion=dosis,presentacion=pres,es_demo=True,defaults={'laboratorio':'Genérico'})
   for j,f in enumerate(farmacias):
    suc=f.sucursales.first()
    Disponibilidad.objects.update_or_create(medicamento=med,sucursal=suc,defaults={'precio':int(1490+i*390+j*420),'en_stock':(i+j)%7!=0})
  self.stdout.write(self.style.SUCCESS('Datos de demostración cargados. Redfarma incluida. Configura direcciones y coordenadas reales de cada sucursal en /admin/.'))
