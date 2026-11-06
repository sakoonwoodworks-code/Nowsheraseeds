from django.db import migrations
from apps.dashboard.reset_helpers import wipe_transactional_data, seed_master_structures

def clean_database_once(apps, schema_editor):
    wipe_transactional_data()
    seed_master_structures()

def reverse_clean(apps, schema_editor):
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('dashboard', '0002_websitefeedback'),
    ]

    operations = [
        migrations.RunPython(clean_database_once, reverse_clean),
    ]
