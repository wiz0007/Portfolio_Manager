import json

from django.core.serializers.json import DjangoJSONEncoder
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from apps.assets.api.v1.idempotency import (
    IdempotencyRaceException,
    compute_canonical_hash,
    extract_valid_idempotency_key,
)
from apps.assets.api.v1.serializers import (
    InvestmentCreateSerializer,
    InvestmentDetailSerializer,
    InvestmentListSerializer,
    InvestmentUpdateSerializer,
)
from apps.assets.models import Investment, InvestmentCreationIdempotencyKey
from apps.portfolios.models import Portfolio
from core.permissions import IsAuthenticatedAndEmailVerified as IsAuthenticated


class InvestmentListCreateView(generics.ListCreateAPIView):
    """
    List investments for a specific portfolio (or user), or record a new investment.
    Guarantees strict user and portfolio ownership boundaries.
    """

    permission_classes = [IsAuthenticated]

    def get_portfolio(self):
        portfolio_id = self.kwargs.get('portfolio_id') or self.request.query_params.get('portfolio_id')
        if not portfolio_id:
            return None
        return get_object_or_404(Portfolio, id=portfolio_id, user=self.request.user)

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return InvestmentCreateSerializer
        return InvestmentListSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Investment.objects.filter(user=user, is_visible=True)

        portfolio_id = self.kwargs.get('portfolio_id') or self.request.query_params.get('portfolio_id')
        if portfolio_id:
            # Enforce that portfolio belongs to this user
            portfolio = self.get_portfolio()
            qs = qs.filter(portfolio=portfolio)

        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(category=category)

        asset_type = self.request.query_params.get('asset_type')
        if asset_type:
            qs = qs.filter(asset_type=asset_type)

        include_archived = self.request.query_params.get('include_archived', '').lower() in ('true', '1', 't')
        if not include_archived:
            qs = qs.filter(is_active=True, portfolio__is_archived=False)

        return qs.select_related('portfolio').order_by('-created_at')

    def create(self, request, *args, **kwargs):
        if not isinstance(request.data, dict):
            return Response(
                {'detail': 'Invalid request payload format; JSON object expected.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        idem_key = extract_valid_idempotency_key(request)
        data = request.data.copy()
        portfolio_id = self.kwargs.get('portfolio_id')
        if portfolio_id:
            portfolio = self.get_portfolio()
            data['portfolio'] = str(portfolio.id)

        try:
            with transaction.atomic(using='default'):
                serializer = self.get_serializer(data=data, context={'request': request})
                serializer.is_valid(raise_exception=True)
                vdata = serializer.validated_data
                target_portfolio = vdata['portfolio']

                # Acquire parent Portfolio lock before writing any idempotency or Investment row
                locked_portfolio = Portfolio.objects.select_for_update().filter(
                    pk=target_portfolio.pk,
                    user=request.user,
                ).first()
                if locked_portfolio is None:
                    return Response(
                        {'portfolio': 'Portfolio not found or unauthorized.'},
                        status=status.HTTP_404_NOT_FOUND,
                    )
                if locked_portfolio.is_archived:
                    return Response(
                        {'portfolio': 'Cannot add investments to an archived portfolio.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                canonical_payload = {
                    'op': 'CREATE_INVESTMENT',
                    'user_id': str(request.user.id),
                    'portfolio_id': str(locked_portfolio.id),
                    'category': vdata.get('category'),
                    'asset_type': vdata.get('asset_type'),
                    'currency': vdata.get('currency'),
                    'display_name': vdata.get('display_name') or '',
                    'instrument_id': str(vdata['instrument'].id) if vdata.get('instrument') else None,
                    'valuation_method': vdata.get('valuation_method'),
                    'initial_value': str(vdata['initial_value']) if vdata.get('initial_value') is not None else None,
                    'current_value': str(vdata['current_value']) if vdata.get('current_value') is not None else None,
                    'notes': vdata.get('notes', ''),
                    'details': getattr(serializer, '_validated_details', {}),
                }
                req_hash = compute_canonical_hash(canonical_payload)

                if idem_key:
                    now = timezone.now()
                    existing = (
                        InvestmentCreationIdempotencyKey.objects.select_for_update()
                        .filter(user=request.user, key=idem_key)
                        .first()
                    )
                    if existing:
                        if existing.expires_at > now:
                            if existing.request_hash == req_hash:
                                return Response(existing.response_body, status=existing.response_status)
                            return Response(
                                {'detail': 'Idempotency key reused with a conflicting investment creation payload.'},
                                status=status.HTTP_409_CONFLICT,
                            )
                        existing.delete()

                instance = serializer.save()
                detail_serializer = InvestmentDetailSerializer(instance, context={'request': request})
                response_data = json.loads(json.dumps(detail_serializer.data, cls=DjangoJSONEncoder))

                if idem_key:
                    try:
                        with transaction.atomic(using='default'):
                            InvestmentCreationIdempotencyKey.objects.create(
                                user=request.user,
                                investment=instance,
                                key=idem_key,
                                request_hash=req_hash,
                                response_body=response_data,
                                response_status=status.HTTP_201_CREATED,
                            )
                    except IntegrityError as exc:
                        raise IdempotencyRaceException(idem_key, req_hash) from exc

                return Response(response_data, status=status.HTTP_201_CREATED)
        except IdempotencyRaceException as race_exc:
            winning = InvestmentCreationIdempotencyKey.objects.filter(
                user=request.user,
                key=race_exc.idem_key,
            ).first()
            if winning and winning.request_hash == race_exc.req_hash:
                return Response(winning.response_body, status=winning.response_status)
            return Response(
                {'detail': 'Idempotency key reused with a conflicting investment creation payload.'},
                status=status.HTTP_409_CONFLICT,
            )

    @extend_schema(
        summary="List Portfolio Investments",
        description="Returns investment holdings owned by the user, optionally filtered by portfolio or category.",
        responses={200: InvestmentListSerializer(many=True)},
        tags=["Investments"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Record New Investment",
        description="Persists a new investment holding, asset-specific details, and initial transaction.",
        request=InvestmentCreateSerializer,
        responses={
            201: InvestmentDetailSerializer,
            400: OpenApiResponse(description="Validation error"),
            404: OpenApiResponse(description="Portfolio not found or unauthorized"),
        },
        tags=["Investments"],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class InvestmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a specific investment holding.
    Cross-user or cross-portfolio attempts return 404 without leaking holding metadata.
    """

    permission_classes = [IsAuthenticated]
    lookup_field = 'id'

    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return InvestmentUpdateSerializer
        return InvestmentDetailSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Investment.objects.filter(user=user, is_visible=True)

        portfolio_id = self.kwargs.get('portfolio_id')
        if portfolio_id:
            # Verify portfolio ownership
            get_object_or_404(Portfolio, id=portfolio_id, user=user)
            qs = qs.filter(portfolio_id=portfolio_id)

        return qs.select_related(
            'portfolio',
            'instrument',
            'cash_detail',
            'deposit_detail',
            'bond_detail',
            'equity_detail',
            'mutual_fund_detail',
            'gold_detail',
            'real_estate_detail',
            'crypto_detail',
        ).prefetch_related('transactions', 'valuations')

    @extend_schema(
        summary="Retrieve Investment Detail",
        description="Returns full investment specifications, child details, ledger transactions, and valuations.",
        responses={
            200: InvestmentDetailSerializer,
            404: OpenApiResponse(description="Investment not found or unauthorized"),
        },
        tags=["Investments"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def _lock_portfolio_and_investment(self, request):
        """
        Lock Portfolio before Investment so customer operations strictly match the
        global Portfolio -> Investment lock ordering without TOCTOU races or deadlocks.
        """
        inv_id = self.kwargs.get(self.lookup_field)
        portfolio_id_kw = self.kwargs.get('portfolio_id')
        if portfolio_id_kw:
            locked_portfolio = get_object_or_404(
                Portfolio.objects.select_for_update(),
                id=portfolio_id_kw,
                user=request.user,
            )
        else:
            ref_pid = (
                Investment.objects.filter(id=inv_id, user=request.user, is_visible=True)
                .values_list('portfolio_id', flat=True)
                .first()
            )
            if ref_pid is None:
                get_object_or_404(Investment, id=inv_id, user=request.user, is_visible=True)
            locked_portfolio = get_object_or_404(
                Portfolio.objects.select_for_update(),
                id=ref_pid,
                user=request.user,
            )

        locked_instance = get_object_or_404(
            Investment.objects.select_for_update(),
            id=inv_id,
            user=request.user,
            portfolio=locked_portfolio,
            is_visible=True,
        )
        return locked_portfolio, locked_instance

    @extend_schema(
        summary="Update Investment",
        description="Modifies editable investment fields and nested child attributes.",
        request=InvestmentUpdateSerializer,
        responses={
            200: InvestmentDetailSerializer,
            400: OpenApiResponse(description="Validation error"),
            404: OpenApiResponse(description="Investment not found or unauthorized"),
        },
        tags=["Investments"],
    )
    def patch(self, request, *args, **kwargs):
        with transaction.atomic(using='default'):
            locked_portfolio, instance = self._lock_portfolio_and_investment(request)
            if locked_portfolio.is_archived:
                return Response(
                    {'detail': 'Investments inside an archived portfolio cannot be modified.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            serializer = self.get_serializer(instance, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            updated_instance = serializer.save()
            detail_serializer = InvestmentDetailSerializer(updated_instance, context={'request': request})
            return Response(detail_serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Delete or Archive Investment",
        description=(
            "Deactivates (archives) an investment holding if it has financial history, or permanently "
            "removes an investment holding if no protected transactions/valuations exist. "
            "Pass ?archive=true to explicitly archive."
        ),
        responses={
            200: OpenApiResponse(description="Investment archived successfully"),
            204: OpenApiResponse(description="Investment permanently deleted successfully"),
            400: OpenApiResponse(description="Cannot permanently delete holding with financial history"),
            404: OpenApiResponse(description="Investment not found or unauthorized"),
        },
        tags=["Investments"],
    )
    def delete(self, request, *args, **kwargs):
        with transaction.atomic(using='default'):
            locked_portfolio, instance = self._lock_portfolio_and_investment(request)
            if locked_portfolio.is_archived:
                return Response(
                    {'detail': 'Investments inside an archived portfolio cannot be modified or deleted.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            has_transactions = instance.transactions.exists()
            has_valuations = instance.valuations.exists()
            archive_requested = request.query_params.get('archive', '').lower() in ('true', '1', 't')

            if has_transactions or has_valuations:
                if archive_requested or not instance.is_active:
                    from django.core.exceptions import ValidationError as DjangoValidationError

                    instance.is_active = False
                    if instance.closed_date is None:
                        instance.closed_date = timezone.now().date()
                    if not instance.closure_reason:
                        instance.closure_reason = 'Archived by account owner'
                    try:
                        instance.assert_valid_closure_date(instance.closed_date)
                    except DjangoValidationError as exc:
                        detail = exc.messages[0] if getattr(exc, 'messages', None) else str(exc)
                        return Response({'detail': detail}, status=status.HTTP_400_BAD_REQUEST)
                    instance.save(update_fields=['is_active', 'closed_date', 'closure_reason', 'updated_at'])
                    return Response(
                        {'status': 'archived', 'message': 'Investment holding archived successfully.'},
                        status=status.HTTP_200_OK,
                    )
                return Response(
                    {
                        'error': 'PROTECTED_FINANCIAL_HISTORY',
                        'detail': (
                            'Cannot permanently delete an investment holding with existing transaction or valuation history. '
                            'Please archive the holding instead by confirming archive (?archive=true).'
                        ),
                        'can_archive': True,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            instance.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
