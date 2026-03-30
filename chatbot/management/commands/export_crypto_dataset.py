import csv
from pathlib import Path
import pandas as pd
from django.core.management.base import BaseCommand
from django.conf import settings

from chatbot.models import (
    CryptoPriceHistory,
    CryptoSocialDaily,
    CryptoOnChainDaily,
    CryptoOrderBookSnapshot,
)


class Command(BaseCommand):
    """
    Exporte l'historique crypto depuis la DB vers un CSV.
    """

    help = "Exporte les donnees crypto (historique, social, onchain, orderbook) vers CSV et Parquet"

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default="datasets/crypto_history.csv",
            help="Chemin du fichier CSV de sortie.",
        )
        parser.add_argument(
            "--parquet",
            default="datasets/crypto_history.parquet",
            help="Chemin du fichier Parquet de sortie.",
        )
        parser.add_argument(
            "--export-social",
            action="store_true",
            help="Exporter les donnees sociales quotidiennes.",
        )
        parser.add_argument(
            "--export-onchain",
            action="store_true",
            help="Exporter les donnees on-chain quotidiennes.",
        )
        parser.add_argument(
            "--export-orderbook",
            action="store_true",
            help="Exporter les snapshots d'order book.",
        )

    def handle(self, *args, **options):
        output = options["output"]
        parquet_output = options["parquet"]
        output_path = Path(settings.BASE_DIR) / output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        parquet_path = Path(settings.BASE_DIR) / parquet_output
        parquet_path.parent.mkdir(parents=True, exist_ok=True)

        qs = CryptoPriceHistory.objects.select_related("asset").order_by("asset__symbol", "date")

        rows = []
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "symbol",
                    "name",
                    "date",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume_from",
                    "volume_to",
                    "currency",
                ]
            )

            for row in qs.iterator():
                record = [
                    row.asset.symbol,
                    row.asset.name,
                    row.date.isoformat(),
                    row.open_price,
                    row.high_price,
                    row.low_price,
                    row.close_price,
                    row.volume_from,
                    row.volume_to,
                    row.currency,
                ]
                writer.writerow(record)
                rows.append(record)

        # Export Parquet (historique)
        df = pd.DataFrame(
            rows,
            columns=[
                "symbol",
                "name",
                "date",
                "open",
                "high",
                "low",
                "close",
                "volume_from",
                "volume_to",
                "currency",
            ],
        )
        df.to_parquet(parquet_path, index=False)

        self.stdout.write(self.style.SUCCESS(f"CSV exporte: {output_path}"))
        self.stdout.write(self.style.SUCCESS(f"Parquet exporte: {parquet_path}"))

        # Exports additionnels
        if options["export_social"]:
            self._export_social(output_path.parent)
        if options["export_onchain"]:
            self._export_onchain(output_path.parent)
        if options["export_orderbook"]:
            self._export_orderbook(output_path.parent)

    def _export_social(self, out_dir):
        path_csv = out_dir / "crypto_social_daily.csv"
        path_parquet = out_dir / "crypto_social_daily.parquet"
        qs = CryptoSocialDaily.objects.select_related("asset").order_by("asset__symbol", "date")
        rows = []
        with open(path_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "symbol",
                    "name",
                    "date",
                    "reddit_active_users",
                    "reddit_posts",
                    "reddit_comments",
                    "twitter_followers",
                    "twitter_statuses",
                    "github_stars",
                    "github_forks",
                    "github_commits",
                ]
            )
            for row in qs.iterator():
                record = [
                    row.asset.symbol,
                    row.asset.name,
                    row.date.isoformat(),
                    row.reddit_active_users,
                    row.reddit_posts,
                    row.reddit_comments,
                    row.twitter_followers,
                    row.twitter_statuses,
                    row.github_stars,
                    row.github_forks,
                    row.github_commits,
                ]
                writer.writerow(record)
                rows.append(record)
        df = pd.DataFrame(
            rows,
            columns=[
                "symbol",
                "name",
                "date",
                "reddit_active_users",
                "reddit_posts",
                "reddit_comments",
                "twitter_followers",
                "twitter_statuses",
                "github_stars",
                "github_forks",
                "github_commits",
            ],
        )
        df.to_parquet(path_parquet, index=False)
        self.stdout.write(self.style.SUCCESS(f"CSV exporte: {path_csv}"))
        self.stdout.write(self.style.SUCCESS(f"Parquet exporte: {path_parquet}"))

    def _export_onchain(self, out_dir):
        path_csv = out_dir / "crypto_onchain_daily.csv"
        path_parquet = out_dir / "crypto_onchain_daily.parquet"
        qs = CryptoOnChainDaily.objects.select_related("asset").order_by("asset__symbol", "date")
        rows = []
        with open(path_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "symbol",
                    "name",
                    "date",
                    "active_addresses",
                    "tx_count",
                    "tx_volume_usd",
                    "hashrate",
                    "difficulty",
                ]
            )
            for row in qs.iterator():
                record = [
                    row.asset.symbol,
                    row.asset.name,
                    row.date.isoformat(),
                    row.active_addresses,
                    row.tx_count,
                    row.tx_volume_usd,
                    row.hashrate,
                    row.difficulty,
                ]
                writer.writerow(record)
                rows.append(record)
        df = pd.DataFrame(
            rows,
            columns=[
                "symbol",
                "name",
                "date",
                "active_addresses",
                "tx_count",
                "tx_volume_usd",
                "hashrate",
                "difficulty",
            ],
        )
        df.to_parquet(path_parquet, index=False)
        self.stdout.write(self.style.SUCCESS(f"CSV exporte: {path_csv}"))
        self.stdout.write(self.style.SUCCESS(f"Parquet exporte: {path_parquet}"))

    def _export_orderbook(self, out_dir):
        path_csv = out_dir / "crypto_orderbook_snapshot.csv"
        path_parquet = out_dir / "crypto_orderbook_snapshot.parquet"
        qs = CryptoOrderBookSnapshot.objects.select_related("asset").order_by("asset__symbol", "captured_at")
        rows = []
        with open(path_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "symbol",
                    "name",
                    "exchange",
                    "currency",
                    "bid",
                    "ask",
                    "spread",
                    "captured_at",
                ]
            )
            for row in qs.iterator():
                record = [
                    row.asset.symbol,
                    row.asset.name,
                    row.exchange,
                    row.currency,
                    row.bid,
                    row.ask,
                    row.spread,
                    row.captured_at.isoformat(),
                ]
                writer.writerow(record)
                rows.append(record)
        df = pd.DataFrame(
            rows,
            columns=[
                "symbol",
                "name",
                "exchange",
                "currency",
                "bid",
                "ask",
                "spread",
                "captured_at",
            ],
        )
        df.to_parquet(path_parquet, index=False)
        self.stdout.write(self.style.SUCCESS(f"CSV exporte: {path_csv}"))
        self.stdout.write(self.style.SUCCESS(f"Parquet exporte: {path_parquet}"))
