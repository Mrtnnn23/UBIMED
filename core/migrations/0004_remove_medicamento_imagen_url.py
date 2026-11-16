from django.db import migrations


class RemoveFieldIfExists(migrations.RemoveField):
    """Handle databases where imagen_url was already deleted manually."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = from_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, model):
            field = model._meta.get_field(self.name)
            with schema_editor.connection.cursor() as cursor:
                columns = schema_editor.connection.introspection.get_table_description(
                    cursor, model._meta.db_table
                )
            if field.column not in {column.name for column in columns}:
                return
        super().database_forwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0003_medicamento_es_demo_medicamento_principio_activo_and_more'),
    ]

    operations = [
        RemoveFieldIfExists(model_name='medicamento', name='imagen_url'),
    ]
