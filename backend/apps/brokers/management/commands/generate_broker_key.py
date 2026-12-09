"""Generate a Fernet key for BROKER_ENCRYPTION_KEY."""
from cryptography.fernet import Fernet
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Generate a Fernet key for broker credential encryption."

    def handle(self, *args, **options):
        key = Fernet.generate_key().decode()
        self.stdout.write(self.style.SUCCESS(key))
        self.stdout.write(
            "Set BROKER_ENCRYPTION_KEY to this value in your environment/secret "
            "manager. Store it securely and never commit it. Changing it makes "
            "existing encrypted credentials undecryptable."
        )
