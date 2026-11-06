from django.core.management.base import BaseCommand
from apps.dashboard.reset_helpers import seed_master_structures

class Command(BaseCommand):
    help = "Sets up production database master records, ERP base URL, and ensures admin user exists"

    def handle(self, *args, **options):
        self.stdout.write("Configuring production master records...")
        seed_master_structures(stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS("[SUCCESS] Production admin user & QR Code Base URL configured: https://nowsheraseed.onrender.com"))
