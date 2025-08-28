from decimal import Decimal
from django.utils import timezone
from invoices.models import ExchangeRate
import os

class ExchangeService:
    @staticmethod
    def convert(amount, from_currency, to_currency):
        if from_currency == to_currency:
            return amount
        rate = ExchangeRate.objects.filter(
            base_currency=from_currency,
            target_currency=to_currency
        ).order_by('-fetched_at').first()
        if not rate:
            raise ValueError(f"No exchange rate from {from_currency} to {to_currency}")
        return (amount * rate.rate).quantize(Decimal('0.01'))

    @staticmethod
    def get_latest_rate(from_currency, to_currency):
        return ExchangeRate.objects.filter(
            base_currency=from_currency,
            target_currency=to_currency
        ).order_by('-fetched_at').first()

def fetch_exchange_rates():
    """
    Stub: Fetch exchange rates from an external API and store them. Use env vars for API key and endpoint.
    """
    api_key = os.environ.get('EXCHANGE_API_KEY')
    endpoint = os.environ.get('EXCHANGE_API_URL', 'https://api.exchangerate-api.com/v4/latest/ZAR')
    # Example: fetch rates and store ExchangeRate objects
    # This is a stub. Implement actual fetching logic in management command.
    pass