from django.core.management.base import BaseCommand
from invoices.services.exchange import fetch_exchange_rates


class Command(BaseCommand):
    help = 'Fetch and store latest exchange rates from external API.'

    def handle(self, *args, **options):
        self.stdout.write('Fetching exchange rates...')
        # Call the stub function (implement real logic here)
        fetch_exchange_rates()
        self.stdout.write(self.style.SUCCESS('Exchange rates fetch complete (stub).'))