from django.core.management.base import BaseCommand
from django.core.management import call_command
from apps.accounts.models import User, Role
from apps.settings_app.models import CompanyProfile
import os

class Command(BaseCommand):
    help = "Sets up production database, erp_base_url, and ensures admin user exists"

    def handle(self, *args, **options):
        self.stdout.write("Checking database content...")
        
        # 1. Only load data from data_backup.json if database is brand new / empty
        from apps.customers.models import Customer
        from apps.inventory.models import Seed
        from apps.trading.models import TradingSalesInvoice

        has_existing_data = Customer.objects.exists() or Seed.objects.exists() or TradingSalesInvoice.objects.exists()
        fixture_path = 'data_backup.json'

        if not has_existing_data and os.path.exists(fixture_path):
            try:
                self.stdout.write("Database is empty. Loading initial data from data_backup.json...")
                call_command('loaddata', fixture_path)
                self.stdout.write(self.style.SUCCESS("Successfully imported initial data_backup.json"))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f"loaddata notice: {e}"))
        else:
            self.stdout.write("Existing database records found. Skipping loaddata to preserve live user data.")

        # 2. Ensure Role exists
        admin_role, _ = Role.objects.get_or_create(
            name=Role.ADMIN,
            defaults={'description': 'System Administrator'}
        )

        # 3. Ensure Admin User exists with active password
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@seederp.com',
                'first_name': 'Super',
                'last_name': 'Admin',
                'is_staff': True,
                'is_superuser': True,
                'role': admin_role
            }
        )
        admin_user.set_password('admin123')
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.is_active = True
        admin_user.role = admin_role
        admin_user.save()

        # 4. Set Company Details and ERP base URL for QR codes to public production domain
        company = CompanyProfile.get_instance()
        company.name = 'NOWSHERA SEED CORPORATION'
        company.phone = '+92 303 9796032'
        company.mobile = '+92 303 9796032'
        company.email = 'chnaeemakram17@gmail.com'
        company.address = 'Sani Pull, Rahim Yar Khan, Punjab, Pakistan'
        company.city = 'Rahim Yar Khan'
        company.erp_base_url = 'https://nowsheraseed.onrender.com'
        company.save()

        # 5. Ensure Default Wastage Types exist
        try:
            from apps.wastage.models import WastageType
            default_types = [
                ('Broken Seed', 'Broken, damaged, or split seeds separated during grading', 35.00),
                ('Husk & Chaff', 'Husk, chaff, straw, and light organic debris separated during aspiration', 12.00),
                ('Low-Grade Screenings', 'Undersized seeds and fine particles screened out during cleaning', 25.00),
            ]
            for w_name, w_desc, w_price in default_types:
                WastageType.objects.get_or_create(
                    name=w_name,
                    defaults={'description': w_desc, 'price_per_kg': w_price}
                )
            self.stdout.write(self.style.SUCCESS("[SUCCESS] Default wastage types verified/created"))
        except Exception as e:
            self.stdout.write(self.style.WARNING(f"Wastage types setup notice: {e}"))

        self.stdout.write(self.style.SUCCESS("[SUCCESS] Production admin user & QR Code Base URL configured: https://nowsheraseed.onrender.com"))
