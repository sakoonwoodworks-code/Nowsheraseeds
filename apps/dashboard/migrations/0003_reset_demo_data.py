from django.db import migrations
from apps.dashboard.reset_helpers import wipe_transactional_data, seed_master_structures

def clean_database_once(apps, schema_editor):
    existing_tables = set(schema_editor.connection.introspection.table_names())
    required_tables = {
        'trading_tradingsalesitem',
        'sales_salesinvoice',
        'purchases_purchaseinvoice',
        'inventory_stockmovement',
        'wastage_wastageinvoice',
        'finance_journalvoucher',
        'expenses_expense',
        'seeds_seed',
        'customers_customer',
        'suppliers_supplier',
        'gatepass_gatepass',
    }
    if not required_tables.issubset(existing_tables):
        return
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
