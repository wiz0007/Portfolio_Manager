import hashlib
import json

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework import serializers as drf_serializers
from rest_framework.response import Response

from apps.assets.api.v1.serializers.details import InvestmentTransactionSerializer
from apps.assets.api.v1.serializers.transaction_entry import RecordTransactionSerializer
from apps.assets.models.investment import Investment
from apps.assets.models.transactions import (
    InvestmentTransaction,
    TransactionIdempotencyKey,
)
from apps.portfolios.models import Portfolio
from core.permissions import IsAuthenticatedAndEmailVerified


def _lock_portfolio_and_investment_for_tx(user, investment_id):
    """Acquire Portfolio -> Investment row locks in canonical order to prevent deadlocks."""
    ref_pid = (
        Investment.objects.filter(id=investment_id, user=user, is_visible=True)
        .values_list('portfolio_id', flat=True)
        .first()
    )
    if ref_pid is None:
        get_object_or_404(Investment, id=investment_id, user=user, is_visible=True)
    locked_portfolio = get_object_or_404(Portfolio.objects.select_for_update(), id=ref_pid, user=user)
    locked_inv = get_object_or_404(
        Investment.objects.select_for_update(),
        id=investment_id,
        portfolio=locked_portfolio,
        user=user,
        is_visible=True,
    )
    return locked_portfolio, locked_inv


class InvestmentTransactionListCreateView(generics.ListCreateAPIView):
    """List or create immutable transactions for an investment holding with concurrency locking."""
    permission_classes = [IsAuthenticatedAndEmailVerified]

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return RecordTransactionSerializer
        return InvestmentTransactionSerializer

    def get_investment(self):
        inv_id = self.kwargs.get('investment_id')
        return get_object_or_404(
            Investment.objects.select_related('portfolio'),
            id=inv_id,
            user=self.request.user,
            is_visible=True,
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['investment'] = self.get_investment()
        return ctx

    def get_queryset(self):
        inv = self.get_investment()
        return InvestmentTransaction.objects.filter(investment=inv).order_by('-transaction_date', '-created_at')

    @extend_schema(
        summary="Record Investment Transaction",
        description="Records an acquisition (BUY), disposal (SELL), dividend, interest, or fee with row-level locking.",
        request=RecordTransactionSerializer,
        responses={201: InvestmentTransactionSerializer},
        tags=["Investments"],
    )
    def post(self, request, *args, **kwargs):
        inv_id = self.kwargs.get('investment_id')
        idem_key = request.headers.get('Idempotency-Key') or request.headers.get('X-Idempotency-Key')
        canonical_payload = json.dumps(request.data, sort_keys=True, default=str)
        req_hash = hashlib.sha256(canonical_payload.encode('utf-8')).hexdigest()

        with transaction.atomic(using='default'):
            locked_portfolio, locked_inv = _lock_portfolio_and_investment_for_tx(request.user, inv_id)
            if locked_portfolio.is_archived:
                return Response(
                    {'detail': 'Transactions cannot be recorded on an archived portfolio.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not locked_inv.is_active:
                return Response(
                    {'detail': 'Transactions cannot be recorded on a closed investment.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # 1. Concurrency-safe durable idempotency re-check after acquiring row-level lock
            if idem_key:
                existing_record = (
                    TransactionIdempotencyKey.objects.select_for_update()
                    .filter(user=request.user, key=idem_key)
                    .first()
                )
                if existing_record:
                    if existing_record.request_hash != req_hash:
                        return Response(
                            {"detail": "Idempotency key reused with a materially different request payload."},
                            status=status.HTTP_409_CONFLICT,
                        )
                    return Response(existing_record.response_body, status=existing_record.response_status)

            serializer = self.get_serializer(data=request.data, context={'investment': locked_inv})
            serializer.is_valid(raise_exception=True)

            tx_type = serializer.validated_data.get('transaction_type', '').upper()
            if tx_type == 'SELL':
                from apps.analytics.services.investment_performance_service import (
                    InvestmentPerformanceService,
                )
                perf = InvestmentPerformanceService.get_investment_performance(locked_inv)
                units = serializer.validated_data.get('units')
                if units > perf.current_quantity:
                    raise drf_serializers.ValidationError(
                        {"units": f"Cannot sell {units} units: holding only contains {perf.current_quantity} units."}
                    )

            tx = serializer.save(
                investment=locked_inv,
                portfolio=locked_inv.portfolio,
                user=request.user,
                currency=locked_inv.currency,
            )
            resp_data = InvestmentTransactionSerializer(tx).data

            if idem_key:
                TransactionIdempotencyKey.objects.create(
                    user=request.user,
                    investment=locked_inv,
                    key=idem_key,
                    request_hash=req_hash,
                    response_body=resp_data,
                    response_status=status.HTTP_201_CREATED,
                )
            return Response(resp_data, status=status.HTTP_201_CREATED)


class InvestmentTransactionReverseView(generics.GenericAPIView):
    """Reverses an existing investment transaction atomically by creating a compensating reversal transaction."""
    permission_classes = [IsAuthenticatedAndEmailVerified]
    serializer_class = InvestmentTransactionSerializer

    @extend_schema(
        summary="Reverse Investment Transaction",
        description="Creates an auditable compensating reversal transaction that inverts the economic effect of the target transaction.",
        responses={201: InvestmentTransactionSerializer},
        tags=["Investments"],
    )
    def post(self, request, investment_id, transaction_id):
        with transaction.atomic(using='default'):
            locked_portfolio, locked_inv = _lock_portfolio_and_investment_for_tx(request.user, investment_id)
            if locked_portfolio.is_archived:
                return Response(
                    {'detail': 'Transactions cannot be reversed on an archived portfolio.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if not locked_inv.is_active:
                return Response(
                    {'detail': 'Transactions cannot be reversed on a closed investment.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            target_tx = get_object_or_404(
                InvestmentTransaction.objects.select_for_update(),
                id=transaction_id,
                investment=locked_inv,
                user=request.user,
            )

            # Idempotency check for reversal
            idempotency_key = request.headers.get('Idempotency-Key') or request.META.get('HTTP_IDEMPOTENCY_KEY')
            request_payload = {
                'reversal_of': str(target_tx.id),
                'reason': request.data.get('reason', ''),
            }
            request_hash = hashlib.sha256(json.dumps(request_payload, sort_keys=True).encode()).hexdigest()

            if idempotency_key:
                existing_key = TransactionIdempotencyKey.objects.select_for_update().filter(
                    user=request.user,
                    key=idempotency_key,
                ).first()
                if existing_key:
                    if existing_key.request_hash == request_hash:
                        return Response(existing_key.response_body, status=existing_key.response_status)
                    return Response(
                        {"detail": "Idempotency key reuse with differing payload is prohibited."},
                        status=status.HTTP_409_CONFLICT,
                    )

            if target_tx.reversal_of_id:
                return Response(
                    {"detail": "Cannot reverse a transaction that is already a reversal."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Check if target_tx is already reversed
            if InvestmentTransaction.objects.filter(reversal_of=target_tx).exists():
                return Response(
                    {"detail": "This transaction has already been reversed."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # G03: Validate reversal against actual transaction-lot dependencies under FIFO
            if target_tx.transaction_type in ('BUY', 'INITIAL_PURCHASE', 'DEPOSIT') and target_tx.units > 0:
                from apps.analytics.services.investment_performance_service import (
                    InvestmentPerformanceService,
                )
                remaining_lot_units = InvestmentPerformanceService.get_remaining_units_for_lot(
                    locked_inv, target_tx.id
                )
                if remaining_lot_units < target_tx.units:
                    consumed = target_tx.units - remaining_lot_units
                    return Response(
                        {
                            "error": "LOT_ALREADY_DISPOSED",
                            "detail": (
                                f"Cannot reverse acquisition transaction: {consumed} of its {target_tx.units} units "
                                f"have already been consumed by subsequent disposal(s) under FIFO lot matching rules. "
                                f"Only {remaining_lot_units} unconsumed units remain in this specific acquisition lot."
                            ),
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            reason = request.data.get('reason', 'User initiated transaction reversal')
            today = timezone.now().date()

            reversal_tx = InvestmentTransaction(
                investment=locked_inv,
                portfolio=locked_inv.portfolio,
                user=request.user,
                transaction_type='REVERSAL',
                transaction_date=today,
                units=target_tx.units,
                price_per_unit=target_tx.price_per_unit,
                amount=target_tx.amount,
                gross_amount=target_tx.gross_amount,
                fees=target_tx.fees,
                taxes=target_tx.taxes,
                currency=target_tx.currency,
                notes=f"Reversal of transaction {target_tx.id}. Reason: {reason}",
                reversal_of=target_tx,
                reversal_reason=reason,
            )
            reversal_tx.save()

            response_data = InvestmentTransactionSerializer(reversal_tx).data
            if idempotency_key:
                TransactionIdempotencyKey.objects.create(
                    user=request.user,
                    key=idempotency_key,
                    request_hash=request_hash,
                    response_body=response_data,
                    response_status=status.HTTP_201_CREATED,
                    investment=locked_inv,
                )

            return Response(response_data, status=status.HTTP_201_CREATED)
