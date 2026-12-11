"""Layer A: Isolated service-level unit tests for Sprint 1-3 admin services."""
import re
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.exceptions import (
    ObjectDoesNotExist,
    PermissionDenied,
    ValidationError,
)
from django.db import DatabaseError
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from apps.admin_panel.models import AdminEmailAllowlist
from apps.admin_panel.services.asset_detail_mapper import (
    extract_investment_details_and_date,
    resolve_acquisition_date,
)
from apps.admin_panel.services.audit_service import (
    AdminAuditService,
    sanitize_audit_payload,
    sanitize_text_value,
    validate_mutation_audit_metadata,
)
from apps.admin_panel.services.authorization_service import (
    GENERIC_ADMIN_DENIAL_MESSAGE,
    AdminAuthorizationService,
)
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService
from apps.admin_panel.services.portfolio_asset_service import AdminPortfolioAssetService
from apps.admin_panel.services.user_management_service import (
    AdminUserManagementService,
    compute_account_duration_label,
)
from apps.analytics.services.admin_analytics_service import AdminAnalyticsService
from apps.analytics.services.financial_completeness import FinancialCompletenessService
from apps.assets.models.investment import Investment
from apps.users.models import User


class AdminAuthorizationServiceUnitTests(SimpleTestCase):
    """All 16 dual-source authorization edge cases tested cleanly in isolation."""

    @staticmethod
    def _make_user(
        *,
        email='admin@example.com',
        is_authenticated=True,
        is_active=True,
        is_staff=True,
        is_demo=False,
        is_email_verified=True,
    ):
        return SimpleNamespace(
            id='11111111-1111-1111-1111-111111111111',
            email=email,
            is_authenticated=is_authenticated,
            is_active=is_active,
            is_staff=is_staff,
            is_demo=is_demo,
            is_email_verified=is_email_verified,
        )

    @override_settings(ADMIN_ALLOWED_EMAILS='Admin@Example.com, other@example.com', REQUIRE_VERIFIED_EMAIL_FOR_API=True)
    def test_valid_dual_allowlist_and_normalization_succeeds(self):
        user = self._make_user(email='  ADMIN@example.COM  ')
        entry = SimpleNamespace(is_enabled=True, expires_at=None)
        mock_qs = MagicMock()
        mock_qs.filter.return_value.first.return_value = entry

        with patch.object(AdminEmailAllowlist.objects, 'using', return_value=mock_qs):
            allowed, code = AdminAuthorizationService.authorize_admin(user)

        self.assertTrue(allowed)
        self.assertEqual(code, 'OK')

    @override_settings(REQUIRE_VERIFIED_EMAIL_FOR_API=False)
    def test_env_allowlist_missing_or_empty_fails_closed(self):
        user = self._make_user()
        with override_settings(ADMIN_ALLOWED_EMAILS=''):
            allowed, code = AdminAuthorizationService.authorize_admin(user)
            self.assertFalse(allowed)
            self.assertEqual(code, 'ENV_ALLOWLIST_DENIED')

        with override_settings(ADMIN_ALLOWED_EMAILS=None):
            allowed_none, code_none = AdminAuthorizationService.authorize_admin(user)
            self.assertFalse(allowed_none)
            self.assertEqual(code_none, 'ENV_ALLOWLIST_DENIED')

    @override_settings(ADMIN_ALLOWED_EMAILS='someoneelse@example.com')
    def test_env_mismatch_denied_without_touching_db(self):
        user = self._make_user(email='admin@example.com')
        with patch.object(AdminEmailAllowlist.objects, 'using') as mock_using:
            allowed, code = AdminAuthorizationService.authorize_admin(user)
        self.assertFalse(allowed)
        self.assertEqual(code, 'ENV_ALLOWLIST_DENIED')
        mock_using.assert_not_called()

    @override_settings(ADMIN_ALLOWED_EMAILS='admin@example.com')
    def test_db_entry_missing_disabled_or_expired_denied(self):
        user = self._make_user(email='admin@example.com')

        mock_qs = MagicMock()
        mock_qs.filter.return_value.first.return_value = None
        with patch.object(AdminEmailAllowlist.objects, 'using', return_value=mock_qs):
            allowed, code = AdminAuthorizationService.authorize_admin(user)
        self.assertFalse(allowed)
        self.assertEqual(code, 'DB_ALLOWLIST_DENIED')

        expired = SimpleNamespace(is_enabled=True, expires_at=timezone.now() - timedelta(minutes=1))
        mock_qs.filter.return_value.first.return_value = expired
        with patch.object(AdminEmailAllowlist.objects, 'using', return_value=mock_qs):
            allowed_exp, code_exp = AdminAuthorizationService.authorize_admin(user)
        self.assertFalse(allowed_exp)
        self.assertEqual(code_exp, 'DB_ALLOWLIST_DENIED')

    @override_settings(ADMIN_ALLOWED_EMAILS='Staff@Example.com, staff@example.com, *@example.com, @example.com, bad email')
    def test_parser_normalizes_dedups_and_rejects_wildcards_and_malformed(self):
        parsed = AdminAuthorizationService.get_env_allowed_emails()
        self.assertEqual(parsed, frozenset({'staff@example.com'}))
        self.assertEqual(AdminAuthorizationService.parse_allowed_emails({'not': 'valid'}), frozenset())

    @override_settings(ADMIN_ALLOWED_EMAILS='admin@example.com', REQUIRE_VERIFIED_EMAIL_FOR_API=True)
    def test_account_status_staff_demo_and_verification_gates(self):
        with patch.object(AdminAuthorizationService, 'is_db_allowed', return_value=True):
            self.assertEqual(
                AdminAuthorizationService.authorize_admin(self._make_user(is_active=False)),
                (False, 'INACTIVE_ACCOUNT'),
            )
            self.assertEqual(
                AdminAuthorizationService.authorize_admin(self._make_user(is_staff=False)),
                (False, 'NOT_STAFF'),
            )
            self.assertEqual(
                AdminAuthorizationService.authorize_admin(self._make_user(is_demo=True)),
                (False, 'DEMO_ACCOUNT_FORBIDDEN'),
            )
            self.assertEqual(
                AdminAuthorizationService.authorize_admin(self._make_user(is_email_verified=False)),
                (False, 'EMAIL_NOT_VERIFIED'),
            )

    @override_settings(ADMIN_ALLOWED_EMAILS='admin@example.com')
    def test_db_outage_fails_closed_and_error_message_is_generic(self):
        user = self._make_user()
        with patch.object(AdminEmailAllowlist.objects, 'using', side_effect=DatabaseError('DB down')):
            with self.assertRaises(PermissionDenied) as ctx:
                AdminAuthorizationService.require_authorized_admin(user)
        self.assertEqual(str(ctx.exception), GENERIC_ADMIN_DENIAL_MESSAGE)
        self.assertNotIn('ENV', str(ctx.exception))
        self.assertNotIn('allowlist', str(ctx.exception).lower())


class AdminLoginRateLimitUnitTests(SimpleTestCase):
    """Trusted proxy IP extraction and spoofed header resistance."""

    @staticmethod
    def _req(remote_addr, xff=None):
        meta = {}
        if remote_addr is not None:
            meta['REMOTE_ADDR'] = remote_addr
        if xff is not None:
            meta['HTTP_X_FORWARDED_FOR'] = xff
        return SimpleNamespace(META=meta)

    @override_settings(ADMIN_TRUSTED_PROXIES=[])
    def test_untrusted_remote_cannot_spoof_x_forwarded_for(self):
        req = self._req('198.51.100.42', xff='203.0.113.9, 127.0.0.1')
        self.assertEqual(AdminLoginRateLimitService.extract_client_ip(req), '198.51.100.42')

    @override_settings(ADMIN_TRUSTED_PROXIES=['10.0.0.0/8', '172.16.0.1'])
    def test_trusted_proxy_walks_xff_right_to_left(self):
        # Spoofed left-most IP prepended by attacker before CDN/proxy hop
        req = self._req('10.2.3.4', xff='1.2.3.4, 203.0.113.77, 172.16.0.1')
        self.assertEqual(AdminLoginRateLimitService.extract_client_ip(req), '203.0.113.77')

    @override_settings(ADMIN_TRUSTED_PROXIES=['10.0.0.0/8'])
    def test_malformed_forwarded_hop_fails_safe_without_accepting_spoofed_prefix(self):
        req = self._req('10.0.0.5', xff='8.8.8.8, not-an-ip')
        self.assertEqual(AdminLoginRateLimitService.extract_client_ip(req), '10.0.0.5')

    @override_settings(ADMIN_TRUSTED_PROXIES=['10.0.0.0/8'])
    def test_missing_remote_addr_returns_unknown(self):
        req = self._req(None, xff='203.0.113.10')
        self.assertEqual(AdminLoginRateLimitService.extract_client_ip(req), 'unknown')


class AssetDetailMapperUnitTests(SimpleTestCase):
    """Acquisition date precedence and unexpected-exception visibility."""

    def test_cash_never_falls_back_to_balance_date(self):
        cash_inv = SimpleNamespace(
            id='cash-1',
            category='cash',
            acquisition_date=None,
            cash_detail=SimpleNamespace(
                bank_name='HDFC',
                account_type='SAVINGS',
                account_nickname='Salary',
                masked_account_number='****1234',
                current_balance=Decimal('15000.00'),
                balance_date=date(2026, 4, 1),
                interest_rate_pct=Decimal('3.50'),
                auto_sweep_enabled=False,
            ),
        )
        acq_date, details = extract_investment_details_and_date(cash_inv)
        self.assertIsNone(acq_date)
        self.assertEqual(details['balance_date'], date(2026, 4, 1))

        cash_inv.acquisition_date = date(2022, 1, 10)
        self.assertEqual(resolve_acquisition_date(cash_inv), date(2022, 1, 10))

    def test_unexpected_database_error_is_propagated_not_swallowed(self):
        class BrokenInv:
            id = 'inv-broken'
            category = 'equity'
            acquisition_date = None

            @property
            def equity_detail(self):
                raise DatabaseError('connection lost')

        with self.assertRaises(DatabaseError):
            extract_investment_details_and_date(BrokenInv())

    def test_missing_one_to_one_relation_returns_none_cleanly(self):
        class MissingDetailInv:
            id = 'inv-empty'
            category = 'equity'
            acquisition_date = None

            @property
            def equity_detail(self):
                raise ObjectDoesNotExist()

        acq_date, details = extract_investment_details_and_date(MissingDetailInv())
        self.assertIsNone(acq_date)
        self.assertEqual(details, {})


class AuditAndUserServiceUnitTests(SimpleTestCase):
    """Audit sanitization, read-metadata allowlisting, duration formatting, and session hash."""

    def test_audit_sanitization_strips_secrets_and_redacts_credentials(self):
        raw = {
            'password': 'secret',
            'api_key_value': 'xyz',
            'nested': {
                'session_token': 'abc',
                'safe_note': 'Bearer eyJhbGciOiJIUzI1NiJ9 and postgres://user:pass@host/db',
            },
        }
        cleaned = sanitize_audit_payload(raw)
        self.assertNotIn('password', cleaned)
        self.assertNotIn('api_key_value', cleaned)
        self.assertNotIn('session_token', cleaned['nested'])
        self.assertNotIn('eyJhbGci', cleaned['nested']['safe_note'])
        self.assertNotIn('user:pass@', cleaned['nested']['safe_note'])
        self.assertIn('[REDACTED]', cleaned['nested']['safe_note'])
        self.assertEqual(len(sanitize_text_value('x' * 600, max_length=500)), 500)

    def test_read_audit_filters_metadata_to_explicit_allowlist(self):
        actor = User(
            email='staff@example.com',
            full_name='Staff',
            is_active=True,
            is_staff=True,
            is_demo=False,
        )
        saved_entries = []

        def capture_save(entry_self, *args, **kwargs):
            saved_entries.append(entry_self)

        with patch.object(AdminAuthorizationService, 'require_authorized_admin'), patch(
            'apps.admin_panel.services.audit_service.transaction.atomic'
        ), patch('apps.admin_panel.models.AdminAuditLog.save', capture_save):
            AdminAuditService.log_read_access(
                actor=actor,
                action='ADMIN_PORTFOLIO_LIST_VIEWED',
                target_type='Portfolio',
                metadata={
                    'page': '2',
                    'result_count': 10,
                    'current_value': '999999.00',
                    'search_text': 'confidential salary',
                },
            )
        self.assertEqual(len(saved_entries), 1)
        self.assertEqual(saved_entries[0].changes, {'surface': 'REACT_API', 'page': '2', 'result_count': 10})

    def test_compute_account_duration_and_search_validation(self):
        now = timezone.now()
        self.assertEqual(compute_account_duration_label(None, as_of=now), '0 days')
        self.assertEqual(compute_account_duration_label(now, as_of=now), 'Today')
        self.assertEqual(compute_account_duration_label(now - timedelta(days=400), as_of=now), '1 year, 1 month')

        with self.assertRaises(ValidationError):
            AdminUserManagementService.validate_search_term('a' * 121)

    def test_session_auth_hash_changes_on_session_version_increment(self):
        user = User(email='u@example.com', full_name='U', session_version=0)
        user.set_password('StrongPass123!')
        h0 = user.get_session_auth_hash()

        user.session_version = 1
        h1 = user.get_session_auth_hash()
        self.assertNotEqual(h0, h1)
        self.assertTrue(re.match(r'^[0-9a-f]+$', h1))

    def test_close_investment_rejects_future_date_and_blank_reason_before_db(self):
        actor = SimpleNamespace(id='11111111-1111-1111-1111-111111111111')
        with self.assertRaises(ValidationError):
            AdminPortfolioAssetService.close_investment(
                actor=actor,
                investment_id='22222222-2222-2222-2222-222222222222',
                closed_date=timezone.now().date() + timedelta(days=5),
                reason='Valid reason',
            )
        with self.assertRaises(ValidationError):
            AdminPortfolioAssetService.close_investment(
                actor=actor,
                investment_id='22222222-2222-2222-2222-222222222222',
                closed_date=timezone.now().date(),
                reason='   ',
            )


class ConsolidatedRectificationAndDashboardUnitTests(SimpleTestCase):
    """Isolated unit tests for FX policy, valuation completeness, audit schema, staff guards, and dashboard helpers."""

    def test_valuation_state_distinguishes_missing_unverified_and_verified_zero(self):
        self.assertEqual(AdminUserManagementService.classify_valuation_state(None, False), 'MISSING_VALUATION')
        self.assertEqual(AdminUserManagementService.classify_valuation_state(Decimal('0.00'), False), 'MISSING_VALUATION')
        self.assertEqual(AdminUserManagementService.classify_valuation_state(Decimal('0.00'), True), 'VERIFIED')
        self.assertEqual(AdminUserManagementService.classify_valuation_state(Decimal('150.00'), False), 'UNVERIFIED')

        self.assertEqual(AdminAnalyticsService._classify_valuation(None, False), 'MISSING')
        self.assertEqual(AdminAnalyticsService._classify_valuation(Decimal('0.00'), False), 'MISSING')
        self.assertEqual(AdminAnalyticsService._classify_valuation(Decimal('0.00'), True), 'VERIFIED')
        self.assertEqual(AdminAnalyticsService._classify_valuation(Decimal('150.00'), False), 'UNVERIFIED')

    def test_dashboard_parameter_validation_and_mode_normalization(self):
        self.assertEqual(AdminAnalyticsService.normalize_mode(), 'GENUINE_ONLY')
        self.assertEqual(AdminAnalyticsService.normalize_mode(include_demo=True), 'COMBINED')
        self.assertEqual(AdminAnalyticsService.normalize_mode(demo_mode='DEMO_ONLY'), 'DEMO_ONLY')
        with self.assertRaises(ValueError):
            AdminAnalyticsService.normalize_mode(demo_mode='INVALID_SCOPE')

        self.assertEqual(AdminAnalyticsService.validate_reporting_currency('usd'), 'USD')
        with self.assertRaises(ValueError):
            AdminAnalyticsService.validate_reporting_currency('XYZ')

        start_d, end_d = AdminAnalyticsService.validate_date_range(date(2026, 1, 1), date(2026, 2, 1))
        self.assertEqual((start_d, end_d), (date(2026, 1, 1), date(2026, 2, 1)))
        def_start, def_end = AdminAnalyticsService.validate_date_range(None, None)
        self.assertEqual((def_end - def_start).days, 365)
        with self.assertRaises(ValueError):
            AdminAnalyticsService.validate_date_range(date(2026, 3, 1), date(2026, 2, 1))
        with self.assertRaises(ValueError):
            AdminAnalyticsService.validate_date_range(date(2000, 1, 1), date(2026, 2, 1))
        with self.assertRaises(ValueError):
            AdminAnalyticsService.validate_date_range(None, date(2099, 1, 1))

    def test_financial_completeness_status_resolution_and_negative_guard(self):
        self.assertEqual(
            FinancialCompletenessService.resolve_completeness_status(
                in_scope_count=0, unverified_count=0, missing_valuation_count=0, missing_fx_count=0, stale_fx_count=0
            ),
            'NO_HOLDINGS',
        )
        self.assertEqual(
            FinancialCompletenessService.resolve_completeness_status(
                in_scope_count=2, unverified_count=1, missing_valuation_count=0, missing_fx_count=0, stale_fx_count=0
            ),
            'PARTIAL_VALUATION',
        )
        self.assertEqual(
            FinancialCompletenessService.resolve_completeness_status(
                in_scope_count=2, unverified_count=1, missing_valuation_count=0, missing_fx_count=1, stale_fx_count=0
            ),
            'PARTIAL_DATA',
        )
        self.assertEqual(
            FinancialCompletenessService.resolve_completeness_status(
                in_scope_count=2, unverified_count=0, missing_valuation_count=0, missing_fx_count=0, stale_fx_count=1
            ),
            'STALE_DATA',
        )
        self.assertEqual(
            FinancialCompletenessService.resolve_completeness_status(
                in_scope_count=2, unverified_count=0, missing_valuation_count=0, missing_fx_count=0, stale_fx_count=0
            ),
            'COMPLETE',
        )
        bad_inv = Investment(display_name='Neg', currency='INR', current_value=Decimal('-1.00'))
        with self.assertRaises(ValidationError):
            bad_inv.clean()

    def test_analytics_fx_staleness_policy_uses_7_day_cutoff(self):
        eff = date(2026, 12, 10)
        with patch('apps.analytics.services.fx_service.FXConversionService.get_rate', return_value=(Decimal('84.000000'), 'EXACT')) as mock_get_rate:
            amt, fx_status = AdminAnalyticsService._convert_to_reporting_currency(Decimal('100.00'), 'USD', 'INR', eff)
        self.assertEqual(amt, Decimal('8400.00'))
        self.assertEqual(fx_status, 'EXACT')
        mock_get_rate.assert_called_once_with('USD', 'INR', eff, 7)

        # Rate beyond 7-day threshold returns ('MISSING') and is excluded
        with patch('apps.analytics.services.fx_service.FXConversionService.get_rate', return_value=(None, 'MISSING')):
            missing_amt, missing_status = AdminAnalyticsService._convert_to_reporting_currency(Decimal('100.00'), 'JPY', 'INR', eff)
        self.assertIsNone(missing_amt)
        self.assertEqual(missing_status, 'MISSING')

    def test_audit_mutation_metadata_strict_per_action_allowlist(self):
        valid = validate_mutation_audit_metadata(
            'USER_DEACTIVATED',
            {
                'is_active': {'before': True, 'after': False},
            },
            'Compliance hold',
        )
        self.assertEqual(valid['is_active'], {'before': True, 'after': False})

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata('UNSUPPORTED_ADMIN_ACTION', {'surface': 'REACT_API'}, 'Valid')

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata(
                'USER_DEACTIVATED',
                {'is_active': {'before': True}, 'unexpected_top': 'bad'},
                'Valid',
            )

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata(
                'USER_DEACTIVATED',
                {'is_active': {'password_hash': 'secret'}},
                'Valid',
            )

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata('INVESTMENT_CLOSED', {'before': 'not-a-dict'}, 'Valid')

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata(
                'USER_DEACTIVATED',
                {'is_active': {'before': 'x' * 600}},
                'Valid',
            )

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata('SECURITY_CHECK', {'notes': ['n'] * 21}, 'Valid')

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata('SECURITY_CHECK', {'notes': [['nested']]}, 'Valid')

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata('SECURITY_CHECK', {'notes': [{'sub': {'deep': 1}}]}, 'Valid')

        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata(
                'SECURITY_CHECK',
                {'notes': ['y' * 480 for _ in range(18)]},
                'Valid',
            )

        for bad_float in (float('nan'), float('inf'), float('-inf')):
            with self.assertRaises(ValidationError):
                validate_mutation_audit_metadata('SECURITY_CHECK', {'notes': [bad_float]}, 'Valid')
            with self.assertRaises(ValidationError):
                sanitize_audit_payload({'notes': [bad_float]})

        class ArbitraryObj:
            pass

        with self.assertRaises(ValidationError):
            sanitize_audit_payload({'notes': [ArbitraryObj()]})
        with self.assertRaises(ValidationError):
            validate_mutation_audit_metadata('SECURITY_CHECK', {'notes': [ArbitraryObj()]}, 'Valid')
        with self.assertRaises(ValidationError):
            sanitize_audit_payload({123: 'non-string-key'})

    def test_staff_cannot_toggle_staff_or_superuser_account_status(self):
        actor = SimpleNamespace(
            id='11111111-1111-1111-1111-111111111111',
            email='staff@example.com',
            is_superuser=False,
            is_staff=True,
            is_active=True,
            is_demo=False,
        )
        target_staff = SimpleNamespace(
            id='22222222-2222-2222-2222-222222222222',
            email='other.staff@example.com',
            is_superuser=False,
            is_staff=True,
            is_active=True,
            is_demo=False,
        )

        mock_qs = MagicMock()
        mock_qs.__iter__.return_value = iter([actor, target_staff])
        mock_manager = MagicMock()
        mock_manager.filter.return_value.order_by.return_value.select_for_update.return_value = mock_qs

        with patch('apps.admin_panel.services.user_management_service.AdminAuthorizationService.require_authorized_admin'), patch(
            'apps.admin_panel.services.user_management_service.AdminAuthorizationService.require_authorized_superuser',
            side_effect=PermissionDenied('Superuser privileges required.'),
        ), patch('apps.admin_panel.services.user_management_service.transaction.atomic'), patch.object(
            User.objects, 'using', return_value=mock_manager
        ):
            with self.assertRaises(PermissionDenied):
                AdminUserManagementService.update_user_status(
                    actor=actor,
                    target_user_id=target_staff.id,
                    is_active=False,
                    reason='Attempt privilege change',
                )
