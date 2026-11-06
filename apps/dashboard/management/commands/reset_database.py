from django.core.management.base import BaseCommand
from apps.dashboard.reset_helpers import wipe_transactional_data, seed_master_structures

class Command(BaseCommand):
    help = "Resets the database by wiping all transactional/test data while preserving admin user and master lookup tables."

    def add_arguments(self, parser):
        parser.add_argument(
            '--noinput',
            action='store_true',
            help='Do not prompt for confirmation before resetting database.',
        )

    def handle(self, *args, **options):
        if not options.get('noinput'):
            confirm = input("Are you sure you want to clean all test data from the database? Type 'yes' to proceed: ")
            if confirm.strip().lower() != 'yes':
                self.stdout.write(self.style.WARNING("Aborted by user."))
                return

        self.stdout.write("Starting database cleanup...")
        wipe_transactional_data(stdout=self.stdout)
        seed_master_structures(stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS("[SUCCESS] Database is now completely clean and ready for fresh production entry."))
