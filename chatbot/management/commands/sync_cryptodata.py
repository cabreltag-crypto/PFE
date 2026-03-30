from django.core.management.base import BaseCommand
from django.conf import settings

from chatbot.crypto.cryptocompare_service import sync_cryptocompare_top


class Command(BaseCommand):
    """
    Synchronise les 500 cryptos principales avec historique >= 6 mois.
    """

    help = "Sync CryptoCompare (top 500, historique >= 6 mois)."

    def handle(self, *args, **options):
        api_key = getattr(settings, "CRYPTOCOMPARE_API_KEY", "")
        tsym = getattr(settings, "CRYPTOCOMPARE_FIAT", "USD")

        self.stdout.write(self.style.WARNING("Sync CryptoCompare (top 500, 2 ans, social/onchain/orderbook)..."))
        sync_cryptocompare_top(
            api_key=api_key,
            top_n=500,
            tsym=tsym,
            history_days=730,
            social_days=730,
            onchain_days=730,
            exchange="Binance",
            progress_callback=self._progress,
        )
        self.stdout.write(self.style.SUCCESS("Sync terminee."))

    def _progress(self, step, current, total):
        if total <= 0:
            return
        percent = (current / total) * 100
        self.stdout.write(f"[{step}] {current}/{total} ({percent:.1f}%)")
