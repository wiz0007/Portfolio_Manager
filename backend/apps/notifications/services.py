import logging
from datetime import timedelta
from decimal import Decimal
from typing import List

from django.utils import timezone

from apps.notifications.models import Notification
from apps.watchlists.models import WatchlistItem

logger = logging.getLogger(__name__)


class AlertEvaluationService:
    """
    Evaluates published market observations against user-configured watchlist target prices.
    Prevents duplicate alert generation and creates durable in-app notifications.
    """

    @classmethod
    def evaluate_watchlist_price_alerts(
        cls,
        instrument,
        current_price: Decimal,
        currency: str = 'INR',
    ) -> List[Notification]:
        """
        Scans all watchlists containing `instrument` that have a `target_price`.
        Creates an in-app notification if the current price meets or breaches the target threshold.
        """
        if current_price is None or current_price <= Decimal('0'):
            return []

        watched_items = WatchlistItem.objects.filter(
            instrument_id=instrument.id,
            target_price__isnull=False,
            user__is_demo=False,
        ).select_related('user')

        created_notifications = []
        now = timezone.now()
        dedup_cutoff = now - timedelta(hours=24)

        for item in watched_items:
            target = item.target_price
            if target is None:
                continue

            # Alert condition: Price reached or exceeded target threshold
            # Trigger when price moves across the target boundary
            triggered = current_price >= target

            if triggered:
                # Deduplication: Check if notification for same instrument & user was already created recently
                already_notified = Notification.objects.filter(
                    user=item.user,
                    notification_type=Notification.NotificationType.PRICE_ALERT,
                    created_at__gte=dedup_cutoff,
                    data__instrument_id=str(instrument.id),
                ).exists()

                if not already_notified:
                    notif = Notification.objects.create(
                        user=item.user,
                        title=f"Price Alert: {instrument.symbol}",
                        message=(
                            f"{instrument.symbol} reached or crossed your target price of "
                            f"{currency} {target:,.2f}. Current market price: {currency} {current_price:,.2f}."
                        ),
                        notification_type=Notification.NotificationType.PRICE_ALERT,
                        data={
                            'instrument_id': str(instrument.id),
                            'symbol': instrument.symbol,
                            'target_price': str(target),
                            'current_price': str(current_price),
                            'currency': currency,
                        },
                    )
                    created_notifications.append(notif)
                    logger.info(
                        "Created watchlist price alert notification for user %s: %s @ %s",
                        item.user.email, instrument.symbol, current_price,
                    )

        return created_notifications
