"""Administrative API views (Sprints 1-4: Foundation, Users, Portfolios, Assets, Dashboard)."""
import logging
from datetime import date

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DatabaseError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admin_panel.api.v1.serializers import (
    AdminDashboardAllocationSerializer,
    AdminDashboardGrowthSerializer,
    AdminDashboardMarketDataSerializer,
    AdminDashboardOverviewSerializer,
    AdminInvestmentCloseSerializer,
    AdminInvestmentListItemSerializer,
    AdminMeSerializer,
    AdminReasonActionSerializer,
    AdminUserAuditActivitySerializer,
    AdminUserInvestmentSerializer,
    AdminUserListItemSerializer,
    AdminUserStatusUpdateSerializer,
)
from apps.admin_panel.models import AdminAuditLog
from apps.admin_panel.permissions import IsAdminStaffUser
from apps.admin_panel.services.activity_log_service import AdminActivityLogService
from apps.admin_panel.services.audit_service import AdminAuditService
from apps.admin_panel.services.portfolio_asset_service import AdminPortfolioAssetService
from apps.admin_panel.services.user_management_service import AdminUserManagementService
from apps.analytics.services.admin_analytics_service import AdminAnalyticsService
from apps.assets.models.investment import AssetCategory, Investment
from apps.portfolios.models import Portfolio
from apps.users.models import User
from core.authentication import EnforcedSessionAuthentication

logger = logging.getLogger(__name__)


class AdminStandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100

    def get_page_size(self, request):
        raw = request.query_params.get(self.page_size_query_param)
        if raw is None or raw == '':
            return self.page_size
        try:
            val = int(raw)
        except (ValueError, TypeError) as exc:
            raise DRFValidationError({'page_size': f'page_size must be an integer between 1 and {self.max_page_size}.'}) from exc
        if val < 1 or val > self.max_page_size:
            raise DRFValidationError({'page_size': f'page_size must be between 1 and {self.max_page_size}.'})
        return val


class AdminBaseAPIView(APIView):
    authentication_classes = [EnforcedSessionAuthentication]
    permission_classes = [IsAdminStaffUser]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        response['Pragma'] = 'no-cache'
        return response


class AdminMeView(AdminBaseAPIView):
    """Verify and return the authenticated administrator's minimal session identity."""

    @extend_schema(
        responses={200: AdminMeSerializer},
        summary='Verify authenticated administrator session',
        tags=['Admin'],
    )
    def get(self, request):
        serializer = AdminMeSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminAssetBreakdownView(AdminBaseAPIView):
    """Asset-first breakdown showing how much each user holds per asset across portfolios."""

    def get(self, request):
        try:
            payload = AdminPortfolioAssetService.get_asset_holdings_breakdown(request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_ASSET_BREAKDOWN_VIEWED',
            target_type='Investment',
            target_id='ASSET_BREAKDOWN',
            surface='REACT_API',
            metadata={
                'category': (request.query_params.get('category') or '').strip() or 'ALL',
                'page': payload['page'],
                'result_count': len(payload['results']),
            },
        )
        return Response(payload, status=status.HTTP_200_OK)


class AdminUserListView(AdminBaseAPIView):
    """Server-side paginated, searchable, filterable, and sortable user directory."""

    pagination_class = AdminStandardPagination

    def get(self, request):
        try:
            qs = AdminUserManagementService.build_filtered_user_queryset(request.query_params)
            ordered = AdminUserManagementService.get_ordered_users(
                qs, request.query_params.get('ordering')
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(ordered, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_USER_LIST_VIEWED',
            target_type='User',
            target_id='COLLECTION',
            surface='REACT_API',
            metadata={
                'page': request.query_params.get('page', '1'),
                'has_search': bool((request.query_params.get('search') or '').strip()),
                'result_count': len(page) if page is not None else 0,
            },
        )
        summaries = AdminUserManagementService.aggregate_user_financials([u.id for u in page])
        serializer = AdminUserListItemSerializer(
            page, many=True, context={'financial_summaries': summaries}
        )
        return paginator.get_paginated_response(serializer.data)


class AdminUserDetailView(AdminBaseAPIView):
    """Return profile, activity timestamps, portfolio summary, and allocation for one user."""

    def get(self, request, user_id: str):
        target, err_resp = _resolve_model_or_error(User.objects.using('default'), user_id, 'User')
        if err_resp is not None:
            return err_resp
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_USER_DETAIL_VIEWED',
            target_type='User',
            target_id=str(target.id),
            surface='REACT_API',
        )
        payload = AdminUserManagementService.get_user_detail_payload(target)
        return Response(payload, status=status.HTTP_200_OK)


class AdminUserPortfoliosView(AdminBaseAPIView):
    """Return paginated portfolios owned strictly by the selected user."""

    pagination_class = AdminStandardPagination

    def get(self, request, user_id: str):
        target, err_resp = _resolve_model_or_error(User.objects.using('default'), user_id, 'User')
        if err_resp is not None:
            return err_resp

        try:
            qs = AdminUserManagementService.get_user_portfolios_queryset(target, request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_USER_PORTFOLIOS_VIEWED',
            target_type='User',
            target_id=str(target.id),
            surface='REACT_API',
            metadata={'page': request.query_params.get('page', '1')},
        )
        serialized_rows = AdminUserManagementService.serialize_portfolio_page(page)
        return paginator.get_paginated_response(serialized_rows)


class AdminUserInvestmentsView(AdminBaseAPIView):
    """Return paginated asset holdings and asset-specific details for the selected user."""

    pagination_class = AdminStandardPagination

    def get(self, request, user_id: str):
        target, err_resp = _resolve_model_or_error(User.objects.using('default'), user_id, 'User')
        if err_resp is not None:
            return err_resp

        qs = (
            Investment.objects.using('default')
            .filter(user=target)
            .select_related(
                'portfolio',
                'cash_detail',
                'deposit_detail',
                'bond_detail',
                'equity_detail',
                'mutual_fund_detail',
                'gold_detail',
                'real_estate_detail',
                'crypto_detail',
            )
            .order_by('-created_at', 'id')
        )

        category = (request.query_params.get('category') or '').strip()
        if category:
            if category not in AssetCategory.values:
                raise DRFValidationError({'category': f"Unsupported asset category '{category}'."})
            qs = qs.filter(category=category)

        portfolio_id = (request.query_params.get('portfolio_id') or '').strip()
        if portfolio_id:
            try:
                parsed_pid = AdminUserManagementService.parse_uuid_or_raise(portfolio_id)
            except DjangoValidationError:
                raise DRFValidationError({'portfolio_id': 'Invalid portfolio UUID.'})
            qs = qs.filter(portfolio_id=parsed_pid)

        is_active = request.query_params.get('is_active')
        if is_active in ('true', 'True', '1'):
            qs = qs.filter(is_active=True)
        elif is_active in ('false', 'False', '0'):
            qs = qs.filter(is_active=False)

        try:
            search = AdminUserManagementService.validate_search_term(request.query_params.get('search'))
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
        if search:
            qs = qs.filter(display_name__icontains=search)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_USER_INVESTMENTS_VIEWED',
            target_type='User',
            target_id=str(target.id),
            surface='REACT_API',
            metadata={'page': request.query_params.get('page', '1')},
        )
        serializer = AdminUserInvestmentSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AdminUserActivityView(AdminBaseAPIView):
    """Return user activity timestamps and administrative status-change audit history."""

    def get(self, request, user_id: str):
        target, err_resp = _resolve_model_or_error(User.objects.using('default'), user_id, 'User')
        if err_resp is not None:
            return err_resp

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_USER_ACTIVITY_VIEWED',
            target_type='User',
            target_id=str(target.id),
            surface='REACT_API',
        )
        logs = (
            AdminAuditLog.objects.using('default')
            .filter(
                target_type='User',
                target_id=str(target.id),
                action__in=('USER_ACTIVATED', 'USER_DEACTIVATED'),
            )
            .select_related('actor')
            .order_by('-created_at')[:50]
        )
        return Response(
            {
                'user_id': str(target.id),
                'date_joined': target.date_joined.isoformat() if target.date_joined else None,
                'last_login': target.last_login.isoformat() if target.last_login else None,
                'last_activity_at': target.last_activity_at.isoformat() if target.last_activity_at else None,
                'admin_status_history': AdminUserAuditActivitySerializer(logs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminUserStatusUpdateView(AdminBaseAPIView):
    """Controlled transactional activation/deactivation of user accounts."""

    def patch(self, request, user_id: str):
        target, err_resp = _resolve_model_or_error(User.objects.using('default'), user_id, 'User')
        if err_resp is not None:
            return err_resp

        serializer = AdminUserStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminUserManagementService.update_user_status(
                actor=request.user,
                target_user_id=target.id,
                is_active=serializer.validated_data['is_active'],
                reason=serializer.validated_data['reason'],
            ),
            'User',
        )


def _resolve_model_or_error(queryset, raw_id: str, label: str):
    try:
        parsed = AdminUserManagementService.parse_uuid_or_raise(raw_id)
    except DjangoValidationError as exc:
        return None, Response({'detail': exc.messages[0]}, status=status.HTTP_400_BAD_REQUEST)

    obj = queryset.filter(pk=parsed).first()
    if obj is None:
        return None, Response({'detail': f'{label} not found.'}, status=status.HTTP_404_NOT_FOUND)
    return obj, None


def _run_admin_mutation(fn, not_found_label: str) -> Response:
    try:
        result = fn()
    except DjangoValidationError as exc:
        raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
    except DjangoPermissionDenied as exc:
        return Response({'detail': str(exc)}, status=status.HTTP_403_FORBIDDEN)
    except LookupError:
        return Response({'detail': f'{not_found_label} not found.'}, status=status.HTTP_404_NOT_FOUND)
    except DatabaseError:
        logger.exception("Database error during administrative operation on %s.", not_found_label)
        return Response(
            {'detail': 'Administrative operation could not be completed due to a database error.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return Response(result, status=status.HTTP_200_OK)


def _parse_dashboard_params(request, *, include_dates: bool = False):
    raw_mode = (request.query_params.get('demo_mode') or 'GENUINE_ONLY').strip()
    try:
        mode = AdminAnalyticsService.normalize_mode(demo_mode=raw_mode)
    except ValueError as exc:
        raise DRFValidationError({'demo_mode': str(exc)}) from exc

    raw_curr = (request.query_params.get('reporting_currency') or 'INR').strip().upper()
    try:
        curr = AdminAnalyticsService.validate_reporting_currency(raw_curr)
    except ValueError as exc:
        raise DRFValidationError({'reporting_currency': str(exc)}) from exc

    if not include_dates:
        return mode, curr, None, None

    start_raw = (request.query_params.get('start_date') or '').strip()
    end_raw = (request.query_params.get('end_date') or '').strip()
    start_d = None
    end_d = None
    if start_raw:
        try:
            start_d = date.fromisoformat(start_raw)
        except ValueError as exc:
            raise DRFValidationError({'start_date': 'Invalid start_date format. Use YYYY-MM-DD.'}) from exc
    if end_raw:
        try:
            end_d = date.fromisoformat(end_raw)
        except ValueError as exc:
            raise DRFValidationError({'end_date': 'Invalid end_date format. Use YYYY-MM-DD.'}) from exc

    try:
        start_d, end_d = AdminAnalyticsService.validate_date_range(start_d, end_d)
    except ValueError as exc:
        raise DRFValidationError({'date_range': str(exc)}) from exc

    return mode, curr, start_d, end_d


class AdminPortfolioListView(AdminBaseAPIView):
    """Cross-customer paginated, searchable, filterable, globally sorted portfolio list."""

    pagination_class = AdminStandardPagination

    def get(self, request):
        try:
            qs = AdminPortfolioAssetService.get_portfolios_queryset(request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_PORTFOLIO_LIST_VIEWED',
            target_type='Portfolio',
            target_id='COLLECTION',
            surface='REACT_API',
            metadata={
                'page': request.query_params.get('page', '1'),
                'has_search': bool((request.query_params.get('search') or '').strip()),
                'result_count': len(page) if page is not None else 0,
            },
        )
        rows = AdminPortfolioAssetService.serialize_portfolio_list_page(page)
        return paginator.get_paginated_response(rows)


class AdminPortfolioDetailView(AdminBaseAPIView):
    """Return portfolio profile, financial summary, and category allocation."""

    def get(self, request, portfolio_id: str):
        portfolio, err = _resolve_model_or_error(
            Portfolio.objects.using('default').select_related('user'),
            portfolio_id,
            'Portfolio',
        )
        if err is not None:
            return err

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_PORTFOLIO_DETAIL_VIEWED',
            target_type='Portfolio',
            target_id=str(portfolio.id),
            surface='REACT_API',
        )
        payload = AdminPortfolioAssetService.get_portfolio_detail_payload(portfolio)
        return Response(payload, status=status.HTTP_200_OK)


class AdminPortfolioInvestmentsView(AdminBaseAPIView):
    """Return paginated investments belonging to a specific portfolio."""

    pagination_class = AdminStandardPagination

    def get(self, request, portfolio_id: str):
        portfolio, err = _resolve_model_or_error(
            Portfolio.objects.using('default').select_related('user'),
            portfolio_id,
            'Portfolio',
        )
        if err is not None:
            return err

        try:
            qs = AdminPortfolioAssetService.get_investments_queryset(
                request.query_params,
                fixed_portfolio=portfolio,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_PORTFOLIO_INVESTMENTS_VIEWED',
            target_type='Portfolio',
            target_id=str(portfolio.id),
            surface='REACT_API',
            metadata={'page': request.query_params.get('page', '1')},
        )
        serializer = AdminInvestmentListItemSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AdminPortfolioArchiveView(AdminBaseAPIView):
    """Controlled administrative portfolio archival preserving all financial history."""

    def post(self, request, portfolio_id: str):
        portfolio, err = _resolve_model_or_error(
            Portfolio.objects.using('default'),
            portfolio_id,
            'Portfolio',
        )
        if err is not None:
            return err

        serializer = AdminReasonActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=request.user,
                portfolio_id=portfolio.id,
                reason=serializer.validated_data['reason'],
            ),
            'Portfolio',
        )


class AdminPortfolioRestoreView(AdminBaseAPIView):
    """Controlled administrative restoration of an archived portfolio."""

    def post(self, request, portfolio_id: str):
        portfolio, err = _resolve_model_or_error(
            Portfolio.objects.using('default'),
            portfolio_id,
            'Portfolio',
        )
        if err is not None:
            return err

        serializer = AdminReasonActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminPortfolioAssetService.restore_portfolio(
                actor=request.user,
                portfolio_id=portfolio.id,
                reason=serializer.validated_data['reason'],
            ),
            'Portfolio',
        )


class AdminInvestmentListView(AdminBaseAPIView):
    """Central cross-customer, DB-paginated administrative investment listing."""

    pagination_class = AdminStandardPagination

    def get(self, request):
        try:
            qs = AdminPortfolioAssetService.get_investments_queryset(request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_INVESTMENT_LIST_VIEWED',
            target_type='Investment',
            target_id='COLLECTION',
            surface='REACT_API',
            metadata={
                'page': request.query_params.get('page', '1'),
                'has_search': bool((request.query_params.get('search') or '').strip()),
                'result_count': len(page) if page is not None else 0,
            },
        )
        serializer = AdminInvestmentListItemSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AdminInvestmentDetailView(AdminBaseAPIView):
    """Return investment general info, financial summary, lifecycle, masked details, and history."""

    def get(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(
            Investment.objects.using('default').select_related(
                'user',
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
            ),
            investment_id,
            'Investment',
        )
        if err is not None:
            return err

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_INVESTMENT_DETAIL_VIEWED',
            target_type='Investment',
            target_id=str(inv.id),
            surface='REACT_API',
        )
        payload = AdminPortfolioAssetService.get_investment_detail_payload(inv)
        return Response(payload, status=status.HTTP_200_OK)


class AdminInvestmentCloseView(AdminBaseAPIView):
    """Controlled transactional investment closure with date & reason validation."""

    def post(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(Investment.objects.using('default'), investment_id, 'Investment')
        if err is not None:
            return err

        serializer = AdminInvestmentCloseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminPortfolioAssetService.close_investment(
                actor=request.user,
                investment_id=inv.id,
                closed_date=serializer.validated_data['closed_date'],
                reason=serializer.validated_data['reason'],
            ),
            'Investment',
        )


class AdminInvestmentReopenView(AdminBaseAPIView):
    """Controlled administrative reopening of a closed investment."""

    def post(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(Investment.objects.using('default'), investment_id, 'Investment')
        if err is not None:
            return err

        serializer = AdminReasonActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminPortfolioAssetService.reopen_investment(
                actor=request.user,
                investment_id=inv.id,
                reason=serializer.validated_data['reason'],
            ),
            'Investment',
        )


class AdminInvestmentHideView(AdminBaseAPIView):
    """Hide investment from customer interface without altering lifecycle or financial history."""

    def post(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(Investment.objects.using('default'), investment_id, 'Investment')
        if err is not None:
            return err

        serializer = AdminReasonActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminPortfolioAssetService.hide_investment(
                actor=request.user,
                investment_id=inv.id,
                reason=serializer.validated_data['reason'],
            ),
            'Investment',
        )


class AdminInvestmentRestoreVisibilityView(AdminBaseAPIView):
    """Restore customer visibility of an investment without altering lifecycle status."""

    def post(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(Investment.objects.using('default'), investment_id, 'Investment')
        if err is not None:
            return err

        serializer = AdminReasonActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        return _run_admin_mutation(
            lambda: AdminPortfolioAssetService.restore_investment_visibility(
                actor=request.user,
                investment_id=inv.id,
                reason=serializer.validated_data['reason'],
            ),
            'Investment',
        )


class AdminInvestmentTransactionsView(AdminBaseAPIView):
    """Paginated read-only transaction history for a specific investment."""

    pagination_class = AdminStandardPagination

    def get(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(Investment.objects.using('default'), investment_id, 'Investment')
        if err is not None:
            return err

        qs = AdminPortfolioAssetService.get_investment_transactions_queryset(inv)
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_INVESTMENT_TRANSACTIONS_VIEWED',
            target_type='Investment',
            target_id=str(inv.id),
            surface='REACT_API',
            metadata={
                'page': request.query_params.get('page', '1'),
                'result_count': len(page) if page is not None else 0,
            },
        )
        rows = [AdminPortfolioAssetService.serialize_transaction_row(tx) for tx in page]
        return paginator.get_paginated_response(rows)


class AdminInvestmentValuationsView(AdminBaseAPIView):
    """Paginated read-only valuation history for a specific investment."""

    pagination_class = AdminStandardPagination

    def get(self, request, investment_id: str):
        inv, err = _resolve_model_or_error(Investment.objects.using('default'), investment_id, 'Investment')
        if err is not None:
            return err

        qs = AdminPortfolioAssetService.get_investment_valuations_queryset(inv)
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_INVESTMENT_VALUATIONS_VIEWED',
            target_type='Investment',
            target_id=str(inv.id),
            surface='REACT_API',
            metadata={
                'page': request.query_params.get('page', '1'),
                'result_count': len(page) if page is not None else 0,
            },
        )
        rows = [AdminPortfolioAssetService.serialize_valuation_row(v) for v in page]
        return paginator.get_paginated_response(rows)


class AdminDashboardOverviewView(AdminBaseAPIView):
    """Platform-wide user, portfolio, AUM, completeness, and wealth distribution overview."""

    def get(self, request):
        mode, curr, _, _ = _parse_dashboard_params(request)
        try:
            overview = AdminAnalyticsService.get_platform_overview(
                demo_mode=mode,
                reporting_currency=curr,
            )
            user_dist = AdminAnalyticsService.get_user_portfolio_distribution(
                demo_mode=mode,
                reporting_currency=curr,
                include_user_rows=False,
            )
        except ValueError as exc:
            raise DRFValidationError({'detail': str(exc)}) from exc
        except DatabaseError:
            logger.exception('Database error generating admin dashboard overview.')
            return Response(
                {'detail': 'Unable to compute platform overview at this time.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_DASHBOARD_OVERVIEW_VIEWED',
            target_type='Dashboard',
            target_id='OVERVIEW',
            surface='REACT_API',
            metadata={'demo_mode': mode, 'reporting_currency': curr},
        )
        overview['tier_distribution'] = user_dist['tier_distribution']
        overview['portfolio_size_distribution'] = user_dist['portfolio_size_distribution']
        return Response(AdminDashboardOverviewSerializer(overview).data, status=status.HTTP_200_OK)


class AdminDashboardAllocationView(AdminBaseAPIView):
    """Platform asset-category distribution with completeness disclosure."""

    def get(self, request):
        mode, curr, _, _ = _parse_dashboard_params(request)
        try:
            payload = AdminAnalyticsService.get_asset_category_distribution(
                demo_mode=mode,
                reporting_currency=curr,
            )
        except ValueError as exc:
            raise DRFValidationError({'detail': str(exc)}) from exc
        except DatabaseError:
            logger.exception('Database error generating admin dashboard asset allocation.')
            return Response(
                {'detail': 'Unable to compute asset allocation at this time.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_DASHBOARD_ALLOCATION_VIEWED',
            target_type='Dashboard',
            target_id='ASSET_ALLOCATION',
            surface='REACT_API',
            metadata={'demo_mode': mode, 'reporting_currency': curr},
        )
        return Response(AdminDashboardAllocationSerializer(payload).data, status=status.HTTP_200_OK)


class AdminDashboardGrowthView(AdminBaseAPIView):
    """Historical recorded-valuation growth timeline with pre-range baseline carry-forward."""

    def get(self, request):
        mode, curr, start_d, end_d = _parse_dashboard_params(request, include_dates=True)
        try:
            payload = AdminAnalyticsService.get_historical_portfolio_growth(
                demo_mode=mode,
                reporting_currency=curr,
                start_date=start_d,
                end_date=end_d,
            )
        except ValueError as exc:
            raise DRFValidationError({'detail': str(exc)}) from exc
        except DatabaseError:
            logger.exception('Database error generating admin dashboard valuation growth.')
            return Response(
                {'detail': 'Unable to compute valuation growth history at this time.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_DASHBOARD_GROWTH_VIEWED',
            target_type='Dashboard',
            target_id='VALUATION_GROWTH',
            surface='REACT_API',
            metadata={
                'demo_mode': mode,
                'reporting_currency': curr,
                'has_date_range': bool(start_d or end_d),
            },
        )
        return Response(AdminDashboardGrowthSerializer(payload).data, status=status.HTTP_200_OK)


class AdminDashboardMarketDataView(AdminBaseAPIView):
    """Market-data scheduler job state and instrument freshness summary."""

    def get(self, request):
        try:
            payload = AdminAnalyticsService.get_market_data_sync_status(include_instruments=False)
        except DatabaseError:
            logger.exception('Database error reading market-data sync status.')
            return Response(
                {'detail': 'Unable to retrieve market-data sync status at this time.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_DASHBOARD_MARKET_DATA_VIEWED',
            target_type='Dashboard',
            target_id='MARKET_DATA',
            surface='REACT_API',
        )
        return Response(AdminDashboardMarketDataSerializer(payload).data, status=status.HTTP_200_OK)


class _AdminGlobalLedgerListBaseView(AdminBaseAPIView):
    """Shared paginated global ledger base view with audited read logging."""

    pagination_class = AdminStandardPagination
    queryset_getter_name = ''
    row_serializer_name = ''
    audit_action = ''
    audit_target_type = ''

    def get(self, request):
        queryset_getter = getattr(AdminPortfolioAssetService, self.queryset_getter_name)
        row_serializer = getattr(AdminPortfolioAssetService, self.row_serializer_name)
        try:
            qs = queryset_getter(request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(qs, request, view=self)
        AdminAuditService.log_read_access(
            actor=request.user,
            action=self.audit_action,
            target_type=self.audit_target_type,
            target_id='COLLECTION',
            surface='REACT_API',
            metadata={
                'page': request.query_params.get('page', '1'),
                'has_search': bool((request.query_params.get('search') or '').strip()),
                'has_date_range': bool(
                    (request.query_params.get('date_from') or '').strip()
                    or (request.query_params.get('date_to') or '').strip()
                ),
                'result_count': len(page) if page is not None else 0,
            },
        )
        rows = [row_serializer(item) for item in page]
        return paginator.get_paginated_response(rows)


class AdminValuationListView(_AdminGlobalLedgerListBaseView):
    """Server-side paginated global view of all customer investment valuations."""

    queryset_getter_name = 'get_global_valuations_queryset'
    row_serializer_name = 'serialize_global_valuation_row'
    audit_action = 'ADMIN_VALUATION_LIST_VIEWED'
    audit_target_type = 'InvestmentValuation'


class AdminTransactionListView(_AdminGlobalLedgerListBaseView):
    """Server-side paginated global ledger view of all customer investment transactions."""

    queryset_getter_name = 'get_global_transactions_queryset'
    row_serializer_name = 'serialize_global_transaction_row'
    audit_action = 'ADMIN_TRANSACTION_LIST_VIEWED'
    audit_target_type = 'InvestmentTransaction'


class AdminActivityLogListView(AdminBaseAPIView):
    """Unified platform activity logs: user presence, >30d inactivity alerts, portfolio creation, and admin audits."""

    def get(self, request):
        try:
            payload = AdminActivityLogService.get_activity_logs(request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_ACTIVITY_LOG_LIST_VIEWED',
            target_type='ActivityLog',
            target_id='COLLECTION',
            surface='REACT_API',
            metadata={
                'page': payload['page'],
                'has_search': bool((request.query_params.get('search') or '').strip()),
                'has_date_range': bool(
                    (request.query_params.get('date_from') or '').strip()
                    or (request.query_params.get('date_to') or '').strip()
                ),
                'demo_mode': (request.query_params.get('demo_mode') or 'ALL').strip().upper(),
                'result_count': len(payload['results']),
            },
        )
        return Response(payload, status=status.HTTP_200_OK)


class AdminUserInactivityView(AdminBaseAPIView):
    """User presence and strictly >30-day inactivity period report."""

    def get(self, request):
        try:
            payload = AdminActivityLogService.get_user_inactivity_report(request.query_params)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)

        AdminAuditService.log_read_access(
            actor=request.user,
            action='ADMIN_USER_INACTIVITY_VIEWED',
            target_type='User',
            target_id='INACTIVITY_REPORT',
            surface='REACT_API',
            metadata={
                'page': payload['page'],
                'has_search': bool((request.query_params.get('search') or '').strip()),
                'demo_mode': (request.query_params.get('demo_mode') or 'ALL').strip().upper(),
                'result_count': len(payload['results']),
            },
        )
        return Response(payload, status=status.HTTP_200_OK)
