from django.contrib import admin

from .models import (
    Conversation,
    Message,
    CryptoAsset,
    CryptoCurrentPrice,
    CryptoPriceHistory,
    CryptoSocialDaily,
    CryptoOnChainDaily,
    CryptoOrderBookSnapshot,
)

# Register your models here.
@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "user", "created_at", "title_is_user_set")
    search_fields = ("title", "user__username")
    list_filter = ("created_at", "title_is_user_set")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "sender", "created_at")
    search_fields = ("text", "conversation__title")
    list_filter = ("sender", "created_at")


@admin.register(CryptoAsset)
class CryptoAssetAdmin(admin.ModelAdmin):
    list_display = ("id", "symbol", "name", "updated_at")
    search_fields = ("symbol", "name")
    list_filter = ("updated_at",)


@admin.register(CryptoCurrentPrice)
class CryptoCurrentPriceAdmin(admin.ModelAdmin):
    list_display = ("id", "asset", "price", "currency", "source_timestamp", "updated_at")
    search_fields = ("asset__symbol", "asset__name")
    list_filter = ("currency", "updated_at")


@admin.register(CryptoPriceHistory)
class CryptoPriceHistoryAdmin(admin.ModelAdmin):
    list_display = ("id", "asset", "date", "close_price", "currency")
    search_fields = ("asset__symbol", "asset__name")
    list_filter = ("currency", "date")


@admin.register(CryptoSocialDaily)
class CryptoSocialDailyAdmin(admin.ModelAdmin):
    list_display = ("id", "asset", "date", "reddit_active_users", "twitter_followers")
    search_fields = ("asset__symbol", "asset__name")
    list_filter = ("date",)


@admin.register(CryptoOnChainDaily)
class CryptoOnChainDailyAdmin(admin.ModelAdmin):
    list_display = ("id", "asset", "date", "active_addresses", "tx_volume_usd", "hashrate")
    search_fields = ("asset__symbol", "asset__name")
    list_filter = ("date",)


@admin.register(CryptoOrderBookSnapshot)
class CryptoOrderBookSnapshotAdmin(admin.ModelAdmin):
    list_display = ("id", "asset", "exchange", "currency", "bid", "ask", "spread", "captured_at")
    search_fields = ("asset__symbol", "asset__name", "exchange")
    list_filter = ("exchange", "currency")
