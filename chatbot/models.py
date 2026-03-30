from django.db import models
from django.contrib.auth.models import User


class Conversation(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    title = models.CharField(max_length=120, blank=True, default="")
    # Si l'utilisateur a modifie le titre, on ne le regenere plus automatiquement
    title_is_user_set = models.BooleanField(default=False)

    def __str__(self):
        return self.title or f"Conversation {self.id}"


class Message(models.Model):
    """
    Un message du chat (user ou bot)
    """
    SENDER_CHOICES = (
        ('user', 'Utilisateur'),
        ('bot', 'Bot'),
    )

    conversation = models.ForeignKey(
        Conversation,
        related_name='messages',
        on_delete=models.CASCADE
    )
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    def __str__(self):
        return f"{self.sender} - {self.text[:30]}"



# Models crypto (ingestion)



class CryptoAsset(models.Model):
    """
    Crypto principale (top N).
    """
    symbol = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.symbol} - {self.name}"


class CryptoCurrentPrice(models.Model):
    """
    Prix courant d'une crypto.
    """
    asset = models.OneToOneField(CryptoAsset, on_delete=models.CASCADE)
    currency = models.CharField(max_length=10, default="USD")
    price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    source_timestamp = models.DateTimeField(null=True, blank=True)
    source_name = models.CharField(max_length=50, default="CryptoCompare")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.asset.symbol} {self.price} {self.currency}"


class CryptoPriceHistory(models.Model):
    """
    Historique journalier d'une crypto.
    """
    asset = models.ForeignKey(CryptoAsset, on_delete=models.CASCADE)
    date = models.DateField()
    currency = models.CharField(max_length=10, default="USD")
    open_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    high_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    low_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    close_price = models.DecimalField(max_digits=20, decimal_places=8, null=True, blank=True)
    volume_from = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    volume_to = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    source_name = models.CharField(max_length=50, default="CryptoCompare")

    class Meta:
        unique_together = ("asset", "date", "currency")
        indexes = [
            models.Index(fields=["asset", "date"]),
        ]

    def __str__(self):
        return f"{self.asset.symbol} {self.date} {self.close_price} {self.currency}"


# ------------------------------
# Donnees sociales, on-chain, order book
# ------------------------------


class CryptoSocialDaily(models.Model):
    """
    Donnees sociales journalières (Reddit/Twitter/GitHub).
    """
    asset = models.ForeignKey(CryptoAsset, on_delete=models.CASCADE)
    date = models.DateField()
    reddit_active_users = models.IntegerField(null=True, blank=True)
    reddit_posts = models.IntegerField(null=True, blank=True)
    reddit_comments = models.IntegerField(null=True, blank=True)
    twitter_followers = models.IntegerField(null=True, blank=True)
    twitter_statuses = models.IntegerField(null=True, blank=True)
    github_stars = models.IntegerField(null=True, blank=True)
    github_forks = models.IntegerField(null=True, blank=True)
    github_commits = models.IntegerField(null=True, blank=True)
    raw_json = models.JSONField(null=True, blank=True)

    class Meta:
        unique_together = ("asset", "date")
        indexes = [
            models.Index(fields=["asset", "date"]),
        ]

    def __str__(self):
        return f"{self.asset.symbol} social {self.date}"


class CryptoOnChainDaily(models.Model):
    """
    Donnees on-chain journalieres.
    """
    asset = models.ForeignKey(CryptoAsset, on_delete=models.CASCADE)
    date = models.DateField()
    active_addresses = models.FloatField(null=True, blank=True)
    tx_count = models.FloatField(null=True, blank=True)
    tx_volume_usd = models.FloatField(null=True, blank=True)
    hashrate = models.FloatField(null=True, blank=True)
    difficulty = models.FloatField(null=True, blank=True)
    raw_json = models.JSONField(null=True, blank=True)

    class Meta:
        unique_together = ("asset", "date")
        indexes = [
            models.Index(fields=["asset", "date"]),
        ]

    def __str__(self):
        return f"{self.asset.symbol} onchain {self.date}"


class CryptoOrderBookSnapshot(models.Model):
    """
    Snapshot periodique de l'order book (L1).
    """
    asset = models.ForeignKey(CryptoAsset, on_delete=models.CASCADE)
    exchange = models.CharField(max_length=50, default="Binance")
    currency = models.CharField(max_length=10, default="USD")
    bid = models.FloatField(null=True, blank=True)
    ask = models.FloatField(null=True, blank=True)
    spread = models.FloatField(null=True, blank=True)
    captured_at = models.DateTimeField(auto_now_add=True)
    raw_json = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f"{self.asset.symbol} ob {self.exchange} {self.captured_at}"
