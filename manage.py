
import os
import sys


# PUNTO DE ENTRADA DE DJANGO
if __name__ == "__main__":

    # CONFIGURACIÓN DEL PROYECTO
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE",
        "config.settings_vercel"
    )

    # EJECUCIÓN DE COMANDOS
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
