
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0001_initial"),
    ]

    # 0001_initial already creates imagen. Keep this migration's name for
    # existing databases, without attempting to create the same column again.
    operations = []
