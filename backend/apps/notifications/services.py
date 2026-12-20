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

        watched_items = list(
            WatchlistItem.objects.filter(
                instrument_id=instrument.id,
                target_price__isnull=False,
                user__is_demo=False,
            ).select_related('user')
        )
        if not watched_items:
            return []

        now = timezone.now()
        dedup_cutoff = now - timedelta(hours=24)

        triggered_items = [
            item for item in watched_items
            if item.target_price is not None and current_price >= item.target_price
        ]
        if not triggered_items:
            return []

        user_ids = [item.user_id for item in triggered_items]
        recent_notifs = Notification.objects.filter(
            user_id__in=user_ids,
            notification_type=Notification.NotificationType.PRICE_ALERT,
            created_at__gte=dedup_cutoff,
        ).values_list('user_id', 'data')
        already_notified_users = {
            uid
            for uid, data in recent_notifs
            if isinstance(data, dict) and str(data.get('instrument_id')) == str(instrument.id)
        }

        to_create: List[Notification] = []
        for item in triggered_items:
            if item.user_id in already_notified_users:
                continue
            target = item.target_price
            already_notified_users.add(item.user_id)
            to_create.append(
                Notification(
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
            )

<<<<<<< Updated upstream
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
=======
        if not to_create:
            return []

        created_notifications = list(Notification.objects.bulk_create(to_create))
        for notif in created_notifications:
            logger.info(
                "Created watchlist price alert notification for user_id=%s: %s @ %s",
                notif.user_id, instrument.symbol, current_price,
            )
>>>>>>> Stashed changes

        return created_notifications
