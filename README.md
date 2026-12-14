# UBIMED

Aplicación académica de Proyecto Integrado para comparar medicamentos entre
farmacias y sucursales. Equipo: Martín, Juan y Luis.

**Sitio publicado:** https://ubimed.vercel.app

El catálogo contiene precios y stock simulados, identificados como tales.
No acredita disponibilidad ni precios reales de las farmacias.

El precio simulado es único para cada producto y cadena: todas las sucursales
de la misma cadena comparten ese precio. Se compara el mismo producto,
laboratorio, concentración y presentación; otros productos y otras cadenas
pueden tener precios diferentes. El stock permanece independiente por sucursal.
Al editar un precio en administración se actualiza ese producto en toda su
cadena. Una sucursal nueva hereda el precio que ya tiene su cadena.

## Funcionalidades

- Búsqueda por nombre, marca o principio activo.
- Comparación por precio, farmacia, stock y cercanía.
- Rutas individuales a Google Maps y búsqueda desde el dispositivo o una dirección
  escrita. Al buscar y elegir una coincidencia se actualizan las distancias, el
  orden por cercanía y el origen de la ruta. Distancias en línea recta.
- Registro, ingreso por correo o usuario y favoritos por cuenta.
- Administración de medicamentos y disponibilidades según permisos.
- Imágenes en Supabase Storage privado mediante enlaces firmados temporales.

## Tecnologías y estructura

Python 3.13, Django 5.2, PostgreSQL y Storage de Supabase, y Vercel.
`core/` contiene modelos, vistas, formularios, plantillas, estáticos y pruebas.
`config/` separa configuración base, Supabase, demostración, pruebas y producción.
Esta es la copia preparada para publicación: `manage.py` y WSGI usan
`config.settings_vercel` por defecto. Para ejecutar localmente, elegir
explícitamente una de las configuraciones indicadas abajo.

## Instalación en Windows

Desde la carpeta que contiene `manage.py`:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Demostración local sin credenciales

Esta configuración crea una base SQLite independiente con datos ficticios.
No utiliza ni modifica la base compartida del equipo ni sus imágenes en nube.

```powershell
.\.venv\Scripts\python.exe manage.py migrate --settings=config.settings_demo
.\.venv\Scripts\python.exe manage.py cargar_demo --settings=config.settings_demo
.\.venv\Scripts\python.exe manage.py createsuperuser --settings=config.settings_demo
.\.venv\Scripts\python.exe manage.py runserver --settings=config.settings_demo
```

Abrir http://127.0.0.1:8000/ y conservar la terminal abierta.
Los datos de esta demostración no equivalen al catálogo de la versión publicada.

## Configuración privada de Supabase

Para trabajar con la base del equipo, obtener las credenciales por un canal
privado. Nunca subirlas al repositorio. La configuración local admite
`.env.supabase` para PostgreSQL, `.env.storage` para imágenes y `.env` para
la configuración general. También admite variables de entorno directamente.

| Variable | Uso |
| --- | --- |
| `SECRET_KEY` | Clave secreta de Django; exclusiva y segura en producción. |
| `SUPABASE_DB_HOST` | Host de PostgreSQL del proyecto. |
| `SUPABASE_DB_USER` | Usuario de conexión. |
| `SUPABASE_DB_PASSWORD` | Contraseña de PostgreSQL. |
| `SUPABASE_DB_PORT` | Puerto proporcionado por Supabase. |
| `SUPABASE_DB_NAME` | Nombre de base; por defecto `postgres`. |
| `SUPABASE_URL` | URL del proyecto Supabase. |
| `SUPABASE_STORAGE_KEY` | Clave privada del backend para Storage. |
| `SUPABASE_STORAGE_BUCKET` | Bucket de imágenes; por defecto `medicamentos`. |

La conexión PostgreSQL exige TLS y usa el esquema privado `ubimed`.
Para desarrollo local, configurar también `DEBUG=True` y
`ALLOWED_HOSTS=127.0.0.1,localhost`, y ejecutar:

```powershell
.\.venv\Scripts\python.exe manage.py runserver --settings=config.settings_supabase
```

**La base del equipo ya está migrada.** No volver a importar datos, no ejecutar
`cargar_demo` ni `flush` con la configuración Supabase. Las operaciones desde
esta versión afectan a los datos compartidos, incluida la web publicada.

## Publicación en Vercel

Se utiliza `config.settings_vercel` con `DEBUG=False`, cookies seguras y HTTPS.
Las variables privadas anteriores se configuran en el proyecto de Vercel;
`DJANGO_SETTINGS_MODULE` debe ser `config.settings_vercel`. Los dominios se
obtienen de `VERCEL_URL` y `VERCEL_PROJECT_PRODUCTION_URL`; `ALLOWED_HOSTS`
permite agregar dominios adicionales separados por comas.

Vercel detecta Django y ejecuta `collectstatic` automáticamente.
El despliegue no importa datos ni ejecuta migraciones automáticamente.
Las imágenes persisten en Storage, fuera del sistema de archivos de Vercel.

## Pruebas y limitaciones

### Revisión de precios anteriores

Para revisar datos previos que todavía tengan precios distintos dentro de una
cadena, el comando siguiente solo informa los cambios y no escribe en la base:

```powershell
.\.venv\Scripts\python.exe manage.py unificar_precios_cadena --settings=config.settings_supabase
```

Para aplicar la normalización de los datos simulados, se exige un archivo de
respaldo nuevo mediante `--aplicar --respaldo ruta_al_respaldo.json`. Se conserva
el precio más frecuente de cada producto/cadena y, si hay empate, el menor
precio existente. No se consultan ni se inventan precios reales. El comando no
modifica stock, imágenes, medicamentos ni sucursales. Guardar el respaldo fuera
del repositorio. No ejecutar una nueva importación de datos para esta tarea.

```powershell
.\.venv\Scripts\python.exe manage.py test core.tests --settings=config.settings_tests
```

Las pruebas usan SQLite temporal en memoria y almacenamiento de imágenes
simulado; no modifican MariaDB ni Supabase. La comprobación pública del sitio
y la descarga de imágenes reales se realizaron por separado al publicar.

CP-005 conserva un fallo esperado: el diseño anterior pedía cinco cadenas en
un mapa conjunto; esta versión abre rutas individuales. No debe registrarse
como un caso aprobado. La precisión de ubicación depende del navegador y del
dispositivo. Las direcciones escritas se consultan en Photon/OpenStreetMap solo
al pulsar «Buscar dirección» o Enter. El usuario elige la coincidencia correcta;
si no se localiza el número, se indica que la ubicación es aproximada. El servicio
externo puede no encontrar una dirección o no estar disponible. Las búsquedas no
se guardan en la base de datos; se utiliza caché temporal para evitar consultas
repetidas y se muestra el proveedor antes de buscar. El servicio público de
Photon se utiliza para búsquedas ocasionales del prototipo; un uso intensivo
requiere contratar o alojar un geocodificador propio.
No se implementó recuperación de contraseña ni verificación de correo.
Storage guarda objetos no estructurados; no equivale a una base documental NoSQL.

## Reportes de problemas: integración documental

La integración preparada utiliza MongoDB Atlas para recibir y revisar reportes
del catálogo. Requiere configurar `MONGODB_URI` y `MONGODB_DB_NAME` de forma
privada; PostgreSQL conserva los datos relacionales. Consultar
[configuración, estado y comprobación pendiente](docs/MONGODB_REPORTES.md).
Se comprobó el envío de un reporte sintético desde la página publicada en Vercel
y su persistencia en Atlas. La lectura y revisión se verificaron en el panel
administrador local contra la misma base en la nube. El panel publicado bloquea
el acceso de usuarios sin permisos. Se conservaron capturas de la comprobación.

## Archivos excluidos de la publicación

Los `.env`, `.venv`, `.vercel`, bases locales, respaldos y estáticos generados
quedan fuera de Git. El repositorio contiene código e instrucciones, sin datos
privados de usuarios ni credenciales reales.
