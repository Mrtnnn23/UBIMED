# Reportes de problemas en MongoDB Atlas

## Estado

Integración comprobada desde Django local con PostgreSQL/Supabase y MongoDB
Atlas reales el 13 de diciembre de 2026. Se envió un reporte sintético desde el
navegador, se consultó en la sección administradora, se marcó como revisado y se
verificó la persistencia tras recargar y mediante una nueva consulta a Atlas.
Las capturas y el registro de comprobación se conservan con los entregables.
También se comprobó el envío desde `https://ubimed.vercel.app`: el documento
llegó a Atlas y el panel publicado rechazó el acceso de una cuenta sin permisos
con HTTP 403. La lectura y revisión del reporte publicado se comprobaron con la
cuenta administradora en Django local, utilizando la misma colección de Atlas.
El usuario de MongoDB tiene `readWrite` únicamente sobre `ubimed` y está limitado
al clúster UBIMED. La URI está en variables privadas de Vercel y archivos `.env`
locales excluidos de Git. Las pruebas automáticas con MongoDB simulado se
realizaron por separado.

Para permitir el acceso desde Vercel Hobby, el propietario autorizó una entrada
de red `0.0.0.0/0`. No elimina la autenticación ni TLS; permite intentar la conexión
desde cualquier IP. Un despliegue con IP de salida fija permitiría restringir la
lista a las direcciones de sus servidores.

## Distribución de los datos

- PostgreSQL/Supabase: medicamentos, cadenas, sucursales, precios, stock,
  cuentas y favoritos. No se trasladan estas tablas.
- Supabase Storage: imágenes de medicamentos.
- MongoDB Atlas: documentos de reportes sobre precio, stock o información
  incorrecta, con una copia del nombre y presentación del medicamento, sucursal
  opcional, descripción, estado y fechas. No se envían cuentas ni correos.

El usuario debe iniciar sesión para reportar. Solo los usuarios activos con
`is_staff=True` pueden consultar reportes y marcarlos como revisados. Esta acción
no cambia automáticamente los precios ni el stock en PostgreSQL.

## Configuración privada

1. Crear un clúster **Free** en MongoDB Atlas, sin contratar funciones pagadas.
2. Crear un usuario de base de datos con rol `readWrite` limitado a la base
   `ubimed`. Es distinto del usuario de la cuenta de Atlas.
3. Configurar la lista de acceso de red para el servidor que realizará la
   conexión. La dirección de salida del equipo local no necesariamente coincide
   con la de Vercel; comprobar ambas antes de publicar.
4. Obtener la URI desde Connect > Drivers > Python. Mantener TLS. Guardarla en
   `.env` local y en las variables privadas del proyecto de Vercel, nunca en Git,
   diapositivas ni capturas. No copiar contraseñas a este documento.

```dotenv
MONGODB_URI=mongodb+srv://USUARIO:CLAVE@HOST/?retryWrites=true&w=majority
MONGODB_DB_NAME=ubimed
```

El ejemplo contiene marcadores, no es una conexión utilizable. Los caracteres
especiales del usuario/clave deben codificarse según el formato URI.
La colección `reportes` se crea con el primer envío. Instalar los requisitos de
Python y reiniciar la aplicación tras configurar las variables. No se necesitan
migraciones SQL para los reportes.

## Procedimiento para repetir la comprobación real

1. Iniciar sesión en UBIMED y elegir «Reportar un problema con este medicamento».
2. Enviar una descripción de prueba claramente identificada, sin datos personales.
3. En Atlas > Browse Collections, abrir `ubimed.reportes` y verificar el documento
   con el mismo medicamento, descripción y estado `pendiente`.
4. Iniciar sesión con la cuenta administradora en UBIMED, abrir «Reportes» y
   comprobar que se consulta el mismo documento desde MongoDB.
5. Marcarlo como revisado. Volver a consultar Atlas y comprobar `estado=revisado`
   y `revisado_en`. Recargar la página para comprobar persistencia.
6. Conservar capturas de escritura, lectura y actualización con fecha, versión
   del código y resultado real. Evitar capturar credenciales o datos personales.

Si el servicio no está configurado o falla, la página devuelve un mensaje de
indisponibilidad. No guarda una copia alternativa en SQL ni confirma un envío
fallido. El catálogo sigue utilizando PostgreSQL.

## Pruebas locales

```powershell
python manage.py test core.tests --settings=config.settings_tests
```

Los casos nuevos comprueban autenticación, permisos, CSRF, validación del tipo,
extensión de descripción, sucursal correspondiente al medicamento, escritura,
lectura con escape de HTML, actualización y fallo de conexión. No conectan a
Atlas ni constituyen evidencia del despliegue.

## Referencias

- [Conexión de controladores a Atlas](https://www.mongodb.com/docs/atlas/driver-connection/)
- [Límites de Atlas Free](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/)
- [Conexión con PyMongo](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/connect/connection-targets/)
