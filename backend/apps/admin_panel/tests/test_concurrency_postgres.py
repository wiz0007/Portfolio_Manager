"""
Layer F: Real multi-connection PostgreSQL concurrency suite (C01-C14).

Uses `TransactionTestCase` + independent OS threads + `threading.Barrier` to force
competing PostgreSQL transactions onto separate database connections and verify
row locking (`select_for_update`), serialization, and rollback invariants.
Skipped automatically when running against SQLite `:memory:`.
"""
import threading
import time
import unittest
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, close_old_connections, connection, connections
from django.db.models import ProtectedError
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.admin_panel.models import (
    AdminAuditLog,
    AdminEmailAllowlist,
    AdminLoginRateLimit,
    allowlist_service_write_scope,
)
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.admin_panel.services.login_rate_limit_service import AdminLoginRateLimitService
from apps.admin_panel.services.portfolio_asset_service import AdminPortfolioAssetService
from apps.admin_panel.services.user_management_service import AdminUserManagementService
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import SharedRateLimit, User
from apps.users.services.password_reset import PasswordResetService
from apps.users.services.rate_limit import check_atomic_rate_limit
from apps.valuation.services.valuation_orchestrator import ValuationOrchestrator


@unittest.skipUnless(
    connection.vendor == 'postgresql',
    'Multi-connection row-lock concurrency tests require PostgreSQL.',
)
@override_settings(
    ADMIN_ALLOWED_EMAILS='super1@example.com,super2@example.com,staff@example.com',
    ADMIN_LOGIN_IP_MAX_ATTEMPTS=10,
    ADMIN_LOGIN_EMAIL_MAX_ATTEMPTS=5,
)
class AdminPostgresConcurrencyTests(TransactionTestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        now = timezone.now()
        self.password = 'StrongPass123!'
        self.super1 = User.objects.create_superuser(
            email='super1@example.com',
            password=self.password,
            full_name='Super One',
        )
        self.super2 = User.objects.create_superuser(
            email='super2@example.com',
            password=self.password,
            full_name='Super Two',
        )
        self.staff = User.objects.create_user(
            email='staff@example.com',
            password=self.password,
            full_name='Staff Admin',
            is_staff=True,
            email_verified_at=now,
        )
        for email in ('super1@example.com', 'super2@example.com', 'staff@example.com'):
            AdminAllowlistService.bootstrap_entry(email=email, enable=True)

        self.customer = User.objects.create_user(
            email='cust.conc@example.com',
            password=self.password,
            full_name='Concurrency Customer',
            email_verified_at=now,
        )
        self.portfolio = Portfolio.objects.create(
            user=self.customer,
            name='Concurrency Portfolio',
            base_currency='INR',
        )
        self.investment = Investment.objects.create(
            user=self.customer,
            portfolio=self.portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Concurrency Cash',
            currency='INR',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('10000.00'),
            current_value=Decimal('10000.00'),
            is_active=True,
            is_visible=True,
        )

    @staticmethod
    def _run_concurrent(fn_a, fn_b):
        barrier = threading.Barrier(2, timeout=15)
        results = [None, None]
        errors = [None, None]

        def worker(idx, fn):
            close_old_connections()
            try:
                barrier.wait()
                results[idx] = fn()
            except Exception as exc:
                errors[idx] = exc
            finally:
                connections.close_all()

        t1 = threading.Thread(target=worker, args=(0, fn_a))
        t2 = threading.Thread(target=worker, args=(1, fn_b))
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)
        assert not t1.is_alive() and not t2.is_alive(), 'Concurrent worker thread timed out.'
        return results, errors

    @staticmethod
    def _run_with_held_row_lock(hold_fn, competitor_fn):
        """
        Deterministically hold a PostgreSQL row lock in Thread A until PostgreSQL
        reports Thread B is blocked in pg_locks (NOT granted), then commit Thread A.
        """
        lock_acquired = threading.Event()
        holder_errors = [None]
        competitor_result = [None]
        competitor_error = [None]

        def holder():
            close_old_connections()
            try:
                from django.db import transaction

                with transaction.atomic(using='default'):
                    hold_fn(lock_acquired)
                    # Wait until competitor actually blocks on a PostgreSQL lock.
                    deadline = time.monotonic() + 5.0
                    observed_wait = False
                    while time.monotonic() < deadline:
                        with connections['default'].cursor() as cur:
                            cur.execute(
                                'SELECT COUNT(*) FROM pg_locks WHERE NOT granted AND pid <> pg_backend_pid()'
                            )
                            if cur.fetchone()[0] > 0:
                                observed_wait = True
                                break
                        time.sleep(0.01)
                    assert observed_wait, 'Expected competitor thread to block on PostgreSQL row lock.'
            except Exception as exc:
                holder_errors[0] = exc
            finally:
                connections.close_all()

        def competitor():
            close_old_connections()
            try:
                assert lock_acquired.wait(timeout=10), 'Timed out waiting for holder to acquire row lock.'
                competitor_result[0] = competitor_fn()
            except Exception as exc:
                competitor_error[0] = exc
            finally:
                connections.close_all()

        t1 = threading.Thread(target=holder)
        t2 = threading.Thread(target=competitor)
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)
        assert not t1.is_alive() and not t2.is_alive(), 'Lock-ordered worker timed out.'
        assert holder_errors[0] is None, f'Lock holder raised unexpected error: {holder_errors[0]}'
        return competitor_result[0], competitor_error[0]

    def test_c01_two_superusers_mutual_deactivation_preserves_last_active_superuser(self):
        results, errors = self._run_concurrent(
            lambda: AdminUserManagementService.update_user_status(
                actor=self.super1, target_user_id=self.super2.id, is_active=False, reason='S1 deactivates S2'
            ),
            lambda: AdminUserManagementService.update_user_status(
                actor=self.super2, target_user_id=self.super1.id, is_active=False, reason='S2 deactivates S1'
            ),
        )
        active_supers = User.objects.filter(is_superuser=True, is_active=True).count()
        self.assertEqual(active_supers, 1)
        success_count = sum(1 for r in results if r and r.get('changed'))
        failure_count = sum(1 for e in errors if isinstance(e, (ValidationError, PermissionDenied)))
        self.assertEqual(success_count, 1)
        self.assertEqual(failure_count, 1)

    def test_c02_staff_status_mutation_concurrent_with_allowlist_revocation(self):
        entry = AdminEmailAllowlist.objects.get(normalized_email=self.staff.email)
        results, errors = self._run_concurrent(
            lambda: AdminUserManagementService.update_user_status(
                actor=self.staff, target_user_id=self.customer.id, is_active=False, reason='Lock customer'
            ),
            lambda: AdminAllowlistService.update_entry(
                actor=self.super1, entry_id=entry.id, is_enabled=False, reason='Offboard staff'
            ),
        )
        self.assertIsNone(errors[1])
        entry.refresh_from_db()
        self.customer.refresh_from_db()
        self.assertFalse(entry.is_enabled)
        # Either staff deactivated customer cleanly BEFORE allowlist disabled, or failed with PermissionDenied
        if self.customer.is_active:
            self.assertIsInstance(errors[0], PermissionDenied)
        else:
            self.assertTrue(results[0]['changed'])

    def test_c03_user_deactivation_concurrent_with_customer_authenticated_request(self):
        cust_client = APIClient()
        self.assertEqual(
            cust_client.post('/api/v1/auth/login/', {'email': self.customer.email, 'password': self.password}, format='json').status_code,
            200,
        )

        results, errors = self._run_concurrent(
            lambda: AdminUserManagementService.update_user_status(
                actor=self.staff, target_user_id=self.customer.id, is_active=False, reason='Suspend access'
            ),
            lambda: cust_client.get('/api/v1/portfolios/').status_code,
        )
        self.assertIsNone(errors[0])
        self.assertIsNone(errors[1])
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        self.assertEqual(self.customer.session_version, 1)
        self.assertIn(results[1], (200, 401, 403))
        # Subsequent request after barrier completion MUST always be rejected
        self.assertIn(cust_client.get('/api/v1/portfolios/').status_code, (401, 403))

    def test_c04_duplicate_or_conflicting_portfolio_archive_mutations_serialize_cleanly(self):
        results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='Archive request A'
            ),
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.super1, portfolio_id=self.portfolio.id, reason='Archive request B'
            ),
        )
        self.portfolio.refresh_from_db()
        self.assertTrue(self.portfolio.is_archived)
        self.assertEqual(sum(1 for r in results if r is not None), 1)
        self.assertEqual(sum(1 for e in errors if isinstance(e, ValidationError)), 1)
        self.assertEqual(
            AdminAuditLog.objects.filter(target_type='Portfolio', target_id=str(self.portfolio.id), action='PORTFOLIO_ARCHIVED').count(),
            1,
        )

    def test_c05_archive_portfolio_concurrent_with_customer_create_investment(self):
        cust_client = APIClient()
        self.assertEqual(
            cust_client.post('/api/v1/auth/login/', {'email': self.customer.email, 'password': self.password}, format='json').status_code,
            200,
        )
        before_count = Investment.objects.filter(portfolio=self.portfolio).count()

        results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='Compliance archive'
            ),
            lambda: cust_client.post(
                f'/api/v1/portfolios/{self.portfolio.id}/investments/',
                {
                    'category': 'cash',
                    'asset_type': 'savings_account',
                    'display_name': 'Race Account',
                    'details': {'bank_name': 'HDFC', 'current_balance': 2500},
                },
                format='json',
            ).status_code,
        )
        self.assertIsNone(errors[0])
        self.portfolio.refresh_from_db()
        self.assertTrue(self.portfolio.is_archived)
        after_count = Investment.objects.filter(portfolio=self.portfolio).count()
        if results[1] == status.HTTP_201_CREATED:
            self.assertEqual(after_count, before_count + 1)
        else:
            self.assertEqual(results[1], status.HTTP_400_BAD_REQUEST)
            self.assertEqual(after_count, before_count)

    def test_c06_archive_portfolio_concurrent_with_customer_portfolio_update(self):
        cust_client = APIClient()
        self.assertEqual(
            cust_client.post('/api/v1/auth/login/', {'email': self.customer.email, 'password': self.password}, format='json').status_code,
            200,
        )

        results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='Freeze portfolio'
            ),
            lambda: cust_client.patch(
                f'/api/v1/portfolios/{self.portfolio.id}/',
                {'name': 'Renamed While Archiving'},
                format='json',
            ).status_code,
        )
        self.assertIsNone(errors[0])
        self.portfolio.refresh_from_db()
        self.assertTrue(self.portfolio.is_archived)
        if results[1] == status.HTTP_400_BAD_REQUEST:
            self.assertEqual(self.portfolio.name, 'Concurrency Portfolio')
        else:
            self.assertEqual(results[1], status.HTTP_200_OK)

    def test_c07_archive_portfolio_concurrent_with_customer_transaction(self):
        cust_client = APIClient()
        self.assertEqual(
            cust_client.post('/api/v1/auth/login/', {'email': self.customer.email, 'password': self.password}, format='json').status_code,
            200,
        )
        results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='Freeze before tx'
            ),
            lambda: cust_client.post(
                f'/api/v1/investments/{self.investment.id}/transactions/',
                {
                    'transaction_type': 'FEE',
                    'transaction_date': timezone.now().date().isoformat(),
                    'amount': '100.00',
                },
                format='json',
            ).status_code,
        )
        self.assertIsNone(errors[0])
        self.portfolio.refresh_from_db()
        self.assertTrue(self.portfolio.is_archived)
        tx_count = InvestmentTransaction.objects.filter(investment=self.investment).count()
        if results[1] == status.HTTP_400_BAD_REQUEST:
            self.assertEqual(tx_count, 0)
        else:
            self.assertEqual(results[1], status.HTTP_201_CREATED)
            self.assertEqual(tx_count, 1)

    def test_c08_archive_portfolio_concurrent_with_valuation_mutation(self):
        _results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='Archive vs valuation'
            ),
            lambda: ValuationOrchestrator.record_manual_valuation(
                investment=self.investment,
                amount=Decimal('15000.00'),
                valuation_date=timezone.now().date(),
                user=self.customer,
                enforce_active_lifecycle=True,
            ),
        )
        self.portfolio.refresh_from_db()
        self.assertTrue(self.portfolio.is_archived)
        val_count = InvestmentValuation.objects.filter(investment=self.investment).count()
        if errors[1] is not None:
            self.assertIsInstance(errors[1], ValidationError)
            self.assertEqual(val_count, 0)
        else:
            self.assertEqual(val_count, 1)

    def test_c09_close_investment_concurrent_with_customer_transaction(self):
        cust_client = APIClient()
        self.assertEqual(
            cust_client.post('/api/v1/auth/login/', {'email': self.customer.email, 'password': self.password}, format='json').status_code,
            200,
        )
        results, _errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.close_investment(
                actor=self.staff,
                investment_id=self.investment.id,
                closed_date=timezone.now().date(),
                reason='Close holding',
            ),
            lambda: cust_client.post(
                f'/api/v1/investments/{self.investment.id}/transactions/',
                {
                    'transaction_type': 'FEE',
                    'transaction_date': timezone.now().date().isoformat(),
                    'amount': '50.00',
                },
                format='json',
            ).status_code,
        )
        self.investment.refresh_from_db()
        self.assertFalse(self.investment.is_active)
        tx_count = InvestmentTransaction.objects.filter(investment=self.investment).count()
        if results[1] == status.HTTP_400_BAD_REQUEST:
            self.assertEqual(tx_count, 0)
        else:
            self.assertEqual(results[1], status.HTTP_201_CREATED)
            self.assertEqual(tx_count, 1)

    def test_c10_close_investment_concurrent_with_manual_valuation(self):
        _results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.close_investment(
                actor=self.staff,
                investment_id=self.investment.id,
                closed_date=timezone.now().date(),
                reason='Close vs valuation',
            ),
            lambda: ValuationOrchestrator.record_manual_valuation(
                investment=self.investment,
                amount=Decimal('12000.00'),
                valuation_date=timezone.now().date(),
                user=self.customer,
                enforce_active_lifecycle=True,
            ),
        )
        self.investment.refresh_from_db()
        self.assertFalse(self.investment.is_active)
        val_count = InvestmentValuation.objects.filter(investment=self.investment).count()
        if errors[1] is not None:
            self.assertIsInstance(errors[1], ValidationError)
            self.assertEqual(val_count, 0)
        else:
            self.assertEqual(val_count, 1)

    def test_c11_duplicate_close_investment_serializes_single_audit_and_rejects_second(self):
        results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.close_investment(
                actor=self.staff,
                investment_id=self.investment.id,
                closed_date=timezone.now().date(),
                reason='Closure A',
            ),
            lambda: AdminPortfolioAssetService.close_investment(
                actor=self.super1,
                investment_id=self.investment.id,
                closed_date=timezone.now().date(),
                reason='Closure B',
            ),
        )
        self.investment.refresh_from_db()
        self.assertFalse(self.investment.is_active)
        self.assertEqual(sum(1 for r in results if r is not None), 1)
        self.assertEqual(sum(1 for e in errors if isinstance(e, ValidationError)), 1)
        self.assertEqual(
            AdminAuditLog.objects.filter(target_type='Investment', target_id=str(self.investment.id), action='INVESTMENT_CLOSED').count(),
            1,
        )

    def test_c12_duplicate_hide_investment_serializes_single_audit(self):
        results, errors = self._run_concurrent(
            lambda: AdminPortfolioAssetService.hide_investment(
                actor=self.staff, investment_id=self.investment.id, reason='Hide A'
            ),
            lambda: AdminPortfolioAssetService.hide_investment(
                actor=self.super1, investment_id=self.investment.id, reason='Hide B'
            ),
        )
        self.investment.refresh_from_db()
        self.assertFalse(self.investment.is_visible)
        self.assertEqual(sum(1 for r in results if r is not None), 1)
        self.assertEqual(sum(1 for e in errors if isinstance(e, ValidationError)), 1)
        self.assertEqual(
            AdminAuditLog.objects.filter(target_type='Investment', target_id=str(self.investment.id), action='INVESTMENT_HIDDEN').count(),
            1,
        )

    def test_c13_concurrent_admin_login_failures_lose_zero_attempts(self):
        _results, errors = self._run_concurrent(
            lambda: AdminLoginRateLimitService.record_failure(
                client_ip='198.51.100.50', submitted_email='target@example.com'
            ),
            lambda: AdminLoginRateLimitService.record_failure(
                client_ip='198.51.100.50', submitted_email='target@example.com'
            ),
        )
        self.assertEqual(errors, [None, None])
        ip_bucket = AdminLoginRateLimit.objects.get(bucket_key='ip:198.51.100.50')
        email_bucket = AdminLoginRateLimit.objects.get(bucket_key='email:target@example.com')
        self.assertEqual(ip_bucket.attempt_count, 2)
        self.assertEqual(email_bucket.attempt_count, 2)

    def test_c14_user_deactivation_concurrent_with_login_attempt_leaves_no_live_access(self):
        cust_client = APIClient()
        _results, _errors = self._run_concurrent(
            lambda: AdminUserManagementService.update_user_status(
                actor=self.staff, target_user_id=self.customer.id, is_active=False, reason='Emergency disable'
            ),
            lambda: cust_client.post(
                '/api/v1/auth/login/', {'email': self.customer.email, 'password': self.password}, format='json'
            ).status_code,
        )
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        # Even if login committed first during the race, customer access post-race must fail cleanly.
        self.assertIn(cust_client.get('/api/v1/portfolios/').status_code, (401, 403))

    def test_c15_postgres_audit_and_ledger_triggers_block_update_delete_truncate(self):
        tx = InvestmentTransaction.objects.create(
            investment=self.investment,
            portfolio=self.portfolio,
            user=self.customer,
            transaction_type='DEPOSIT',
            transaction_date=timezone.now().date(),
            amount=Decimal('250.0000'),
            gross_amount=Decimal('250.0000'),
            currency='INR',
        )
        val = InvestmentValuation.objects.create(
            investment=self.investment,
            valuation_date=timezone.now().date(),
            amount=Decimal('10250.00'),
            currency='INR',
            valuation_method='BANK_BALANCE',
            source='MANUAL',
            created_by=self.customer,
        )

        with self.assertRaises(DatabaseError):
            with connections['default'].cursor() as cursor:
                cursor.execute('TRUNCATE TABLE admin_audit_logs;')

        for sql in (
            f"UPDATE investment_transactions SET amount = 1 WHERE id = '{tx.id}';",
            f"DELETE FROM investment_transactions WHERE id = '{tx.id}';",
            'TRUNCATE TABLE investment_transactions;',
            f"UPDATE investment_valuations SET amount = 1 WHERE id = '{val.id}';",
            f"DELETE FROM investment_valuations WHERE id = '{val.id}';",
            'TRUNCATE TABLE investment_valuations;',
        ):
            with self.assertRaises(DatabaseError):
                with connections['default'].cursor() as cursor:
                    cursor.execute(sql)

    def test_c16_deterministic_row_lock_blocks_and_revalidates_portfolio_and_user_status(self):
        def hold_portfolio_and_archive(lock_acquired):
            locked = Portfolio.objects.using('default').select_for_update().get(pk=self.portfolio.id)
            lock_acquired.set()
            locked.is_archived = True
            locked.save(update_fields=['is_archived'])

        _, err_arch = self._run_with_held_row_lock(
            hold_portfolio_and_archive,
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='Blocked by row lock'
            ),
        )
        self.assertIsInstance(err_arch, ValidationError)
        self.portfolio.refresh_from_db()
        self.assertTrue(self.portfolio.is_archived)

        def hold_user_and_deactivate(lock_acquired):
            locked_user = User.objects.using('default').select_for_update().get(pk=self.customer.id)
            lock_acquired.set()
            locked_user.is_active = False
            locked_user.session_version += 1
            locked_user.save(update_fields=['is_active', 'session_version'])

        res_status, err_status = self._run_with_held_row_lock(
            hold_user_and_deactivate,
            lambda: AdminUserManagementService.update_user_status(
                actor=self.staff, target_user_id=self.customer.id, is_active=False, reason='No-op after lock release'
            ),
        )
        self.assertIsNone(err_status)
        self.assertFalse(res_status['changed'])

    def test_c17_concurrent_transaction_idempotency_same_and_cross_investment(self):
        inv2 = Investment.objects.create(
            user=self.customer,
            portfolio=self.portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Concurrency Cash Two',
            currency='INR',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('5000.00'),
            current_value=Decimal('5000.00'),
            is_active=True,
            is_visible=True,
        )
        payload = {
            'transaction_type': 'FEE',
            'transaction_date': timezone.now().date().isoformat(),
            'amount': '150.00',
        }
        c1 = APIClient()
        c2 = APIClient()
        c1.force_authenticate(user=self.customer)
        c2.force_authenticate(user=self.customer)

        results, errors = self._run_concurrent(
            lambda: c1.post(
                f'/api/v1/investments/{self.investment.id}/transactions/',
                payload,
                format='json',
                HTTP_IDEMPOTENCY_KEY='pg-conc-key-1',
            ).status_code,
            lambda: c2.post(
                f'/api/v1/investments/{inv2.id}/transactions/',
                payload,
                format='json',
                HTTP_IDEMPOTENCY_KEY='pg-conc-key-1',
            ).status_code,
        )
        self.assertEqual(errors, [None, None])
        self.assertEqual(sorted(results), [201, 409])
        self.assertEqual(InvestmentTransaction.objects.filter(user=self.customer).count(), 1)

    def test_c18_concurrent_password_reset_token_single_use_only(self):
        uid, token = PasswordResetService.generate_reset_credentials(self.customer)
        old_hash = self.customer.get_session_auth_hash()
        results, errors = self._run_concurrent(
            lambda: PasswordResetService.confirm_password_reset_by_token(
                uid=uid, token=token, new_password='ValidConcurrentPass#1!'
            ),
            lambda: PasswordResetService.confirm_password_reset_by_token(
                uid=uid, token=token, new_password='ValidConcurrentPass#2!'
            ),
        )
        self.assertEqual(sum(1 for r in results if r is not None), 1)
        self.assertEqual(sum(1 for e in errors if isinstance(e, ValidationError)), 1)
        self.customer.refresh_from_db()
        self.assertNotEqual(self.customer.get_session_auth_hash(), old_hash)

    def test_c19_concurrent_shared_rate_limit_db_fallback_atomicity(self):
        results, errors = self._run_concurrent(
            lambda: check_atomic_rate_limit('pg:shared:bucket', max_requests=10, window_seconds=60, force_db=True),
            lambda: check_atomic_rate_limit('pg:shared:bucket', max_requests=10, window_seconds=60, force_db=True),
        )
        self.assertEqual(errors, [None, None])
        self.assertEqual(results, [True, True])
        self.assertEqual(SharedRateLimit.objects.get(bucket_key='pg:shared:bucket').attempt_count, 2)

    def test_c20_concurrent_duplicate_transaction_reversal_rejected(self):
        orig_tx = InvestmentTransaction.objects.create(
            investment=self.investment,
            portfolio=self.portfolio,
            user=self.customer,
            transaction_type='FEE',
            transaction_date=timezone.now().date(),
            amount=Decimal('100.0000'),
            gross_amount=Decimal('100.0000'),
            currency='INR',
        )
        c1 = APIClient()
        c2 = APIClient()
        c1.force_authenticate(user=self.customer)
        c2.force_authenticate(user=self.customer)

        results, errors = self._run_concurrent(
            lambda: c1.post(
                f'/api/v1/investments/{self.investment.id}/transactions/{orig_tx.id}/reverse/',
                {'reason': 'Duplicate click A'},
                format='json',
            ).status_code,
            lambda: c2.post(
                f'/api/v1/investments/{self.investment.id}/transactions/{orig_tx.id}/reverse/',
                {'reason': 'Duplicate click B'},
                format='json',
            ).status_code,
        )
        self.assertEqual(errors, [None, None])
        self.assertEqual(sorted(results), [201, 400])
        self.assertEqual(InvestmentTransaction.objects.filter(reversal_of=orig_tx).count(), 1)

    def test_c21_concurrent_investment_creation_idempotency_race(self):
        c1 = APIClient()
        c2 = APIClient()
        c1.force_authenticate(user=self.customer)
        c2.force_authenticate(user=self.customer)
        payload = {
            'category': 'cash',
            'asset_type': 'savings_account',
            'display_name': 'Concurrent Idempotent Savings',
            'currency': 'INR',
            'valuation_method': 'BANK_BALANCE',
            'details': {'bank_name': 'ICICI', 'current_balance': '15000.00', 'balance_date': '2026-12-01'},
        }
        r_a = []
        r_b = []

        def create_a():
            resp = c1.post(
                f'/api/v1/portfolios/{self.portfolio.id}/investments/',
                payload,
                format='json',
                HTTP_IDEMPOTENCY_KEY='pg-inv-create-1',
            )
            r_a.append((resp.status_code, resp.data.get('id')))
            return resp.status_code

        def create_b():
            resp = c2.post(
                f'/api/v1/portfolios/{self.portfolio.id}/investments/',
                payload,
                format='json',
                HTTP_IDEMPOTENCY_KEY='pg-inv-create-1',
            )
            r_b.append((resp.status_code, resp.data.get('id')))
            return resp.status_code

        results, errors = self._run_concurrent(create_a, create_b)
        self.assertEqual(errors, [None, None])
        self.assertEqual(results, [201, 201])
        self.assertEqual(r_a[0][1], r_b[0][1])
        self.assertEqual(Investment.objects.filter(display_name='Concurrent Idempotent Savings').count(), 1)
        self.assertEqual(InvestmentTransaction.objects.filter(investment_id=r_a[0][1]).count(), 1)
        self.assertEqual(InvestmentValuation.objects.filter(investment_id=r_a[0][1]).count(), 1)

    def test_c22_allowlist_revocation_blocks_inflight_admin_mutation_deterministically(self):
        entry = AdminEmailAllowlist.objects.get(normalized_email=self.staff.email)

        def hold_and_disable_entry(lock_acquired):
            locked_entry = AdminEmailAllowlist.objects.using('default').select_for_update().get(pk=entry.id)
            lock_acquired.set()
            locked_entry.is_enabled = False
            with allowlist_service_write_scope():
                locked_entry.save(update_fields=['is_enabled', 'updated_at'])

        _, err = self._run_with_held_row_lock(
            hold_and_disable_entry,
            lambda: AdminPortfolioAssetService.archive_portfolio(
                actor=self.staff, portfolio_id=self.portfolio.id, reason='In-flight after revocation'
            ),
        )
        self.assertIsInstance(err, PermissionDenied)
        self.portfolio.refresh_from_db()
        self.assertFalse(self.portfolio.is_archived)

    def test_c23_postgres_valuation_creator_delete_protected_and_triggers_intact(self):
        val = InvestmentValuation.objects.create(
            investment=self.investment,
            valuation_date=timezone.now().date(),
            amount=Decimal('10500.00'),
            currency='INR',
            valuation_method='BANK_BALANCE',
            source='MANUAL',
            created_by=self.customer,
        )
        with self.assertRaises(ProtectedError):
            self.customer.delete()
        val.refresh_from_db()
        self.assertEqual(val.created_by_id, self.customer.id)
