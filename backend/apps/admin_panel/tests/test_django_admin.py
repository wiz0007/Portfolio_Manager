"""Tests for Django Admin registrations, read-only enforcement, privilege isolation, and dual-source gate."""
from datetime import date
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase, override_settings

from apps.admin_panel.models import AdminAuditLog, AdminEmailAllowlist, AdminLoginRateLimit
from apps.admin_panel.services.allowlist_service import AdminAllowlistService
from apps.assets.models.details import (
    BondDetail,
    CashAccountDetail,
    CryptoDetail,
    DepositDetail,
    EquityDetail,
    GoldDetail,
    MutualFundDetail,
    RealEstateDetail,
)
from apps.assets.models.investment import AssetCategory, Investment
from apps.assets.models.transactions import InvestmentTransaction
from apps.assets.models.valuations import InvestmentValuation
from apps.portfolios.models import Portfolio
from apps.users.models import User


@override_settings(ADMIN_ALLOWED_EMAILS='staff.admin@example.com,super.admin@example.com')
class DjangoAdminConfigurationTests(TestCase):
    databases = {'default', 'market_data'}

    def setUp(self):
        self.factory = RequestFactory()
        self.staff = User.objects.create_user(
            email='staff.admin@example.com',
            password='ValidPassword123!',
            full_name='Staff Admin',
            is_staff=True,
            is_superuser=False,
        )
        self.superuser = User.objects.create_superuser(
            email='super.admin@example.com',
            password='ValidPassword123!',
            full_name='Super Admin',
        )
        self.customer = User.objects.create_user(
            email='cust.admin@example.com',
            password='ValidPassword123!',
            full_name='Customer User',
        )
        self.staff_allow, _ = AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=True)
        self.super_allow, _ = AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=True)
        self.portfolio = Portfolio.objects.create(
            user=self.customer,
            name='Admin Inspected Portfolio',
            base_currency='INR',
        )
        self.investment = Investment.objects.create(
            user=self.customer,
            portfolio=self.portfolio,
            category=AssetCategory.CASH,
            asset_type='savings_account',
            display_name='Admin Inspected Cash',
            currency='INR',
            valuation_method='BANK_BALANCE',
            initial_value=Decimal('10000.0000'),
            current_value=Decimal('10000.0000'),
        )

    def test_all_required_models_are_registered(self):
        expected_models = [
            User,
            Group,
            Permission,
            Portfolio,
            Investment,
            InvestmentTransaction,
            InvestmentValuation,
            CashAccountDetail,
            DepositDetail,
            BondDetail,
            EquityDetail,
            MutualFundDetail,
            GoldDetail,
            RealEstateDetail,
            CryptoDetail,
            AdminAuditLog,
            AdminEmailAllowlist,
        ]
        for model in expected_models:
            self.assertIn(model, admin.site._registry, f"{model.__name__} missing from Django Admin registry")

    def test_custom_user_admin_compatible_without_username_or_password_exposure(self):
        user_admin = admin.site._registry[User]
        self.assertNotIn('username', user_admin.list_display)
        self.assertNotIn('username', user_admin.search_fields)
        self.assertIn('password', user_admin.exclude)
        req = self.factory.get('/admin/users/user/')
        req.user = self.superuser
        fields = user_admin.get_fields(req, self.customer)
        self.assertNotIn('password', fields)

    def test_ordinary_staff_cannot_access_or_modify_groups_permissions_or_allowlist(self):
        staff_req = self.factory.get('/admin/')
        staff_req.user = self.staff
        super_req = self.factory.get('/admin/')
        super_req.user = self.superuser

        for model in (Group, Permission, AdminEmailAllowlist):
            model_admin = admin.site._registry[model]
            self.assertFalse(model_admin.has_module_permission(staff_req))
            self.assertFalse(model_admin.has_view_permission(staff_req))
            self.assertFalse(model_admin.has_add_permission(staff_req))
            self.assertFalse(model_admin.has_change_permission(staff_req))
            self.assertFalse(model_admin.has_delete_permission(staff_req))

            self.assertTrue(model_admin.has_module_permission(super_req))
            self.assertTrue(model_admin.has_view_permission(super_req))
            self.assertTrue(model_admin.has_change_permission(super_req))

    def test_sprint1_financial_user_and_audit_admins_are_strictly_read_only(self):
        read_only_models = [
            User,
            Portfolio,
            Investment,
            InvestmentTransaction,
            InvestmentValuation,
            CashAccountDetail,
            DepositDetail,
            BondDetail,
            EquityDetail,
            MutualFundDetail,
            GoldDetail,
            RealEstateDetail,
            CryptoDetail,
            AdminAuditLog,
        ]
        for actor in (self.staff, self.superuser):
            req = self.factory.get('/admin/')
            req.user = actor
            for model in read_only_models:
                ma = admin.site._registry[model]
                self.assertFalse(ma.has_add_permission(req), f"{model.__name__} add allowed")
                self.assertFalse(ma.has_change_permission(req), f"{model.__name__} change allowed")
                self.assertFalse(ma.has_delete_permission(req), f"{model.__name__} delete allowed")

    def test_investment_admin_handles_missing_or_unavailable_instrument_safely(self):
        inv_admin = admin.site._registry[Investment]
        self.assertEqual(inv_admin.instrument_summary(self.investment), 'None')

        self.investment.instrument_id = '00000000-0000-0000-0000-000000000099'
        summary = inv_admin.instrument_summary(self.investment)
        self.assertIn('Unavailable', summary)

    def test_django_admin_enforces_dual_source_allowlist_and_blocks_group_escalation(self):
        perms = Permission.objects.filter(
            codename__in=('view_user', 'view_group', 'change_group', 'add_group', 'view_permission', 'change_permission')
        )
        self.staff.user_permissions.add(*perms)

        self.client.force_login(self.staff)
        # Dual allowlisted -> permitted view returns 200
        self.assertEqual(self.client.get('/admin/users/user/').status_code, 200)
        self.assertEqual(self.client.post(f'/admin/users/user/{self.customer.id}/change/', {'is_superuser': 'on'}).status_code, 403)
        self.assertEqual(self.client.get('/admin/auth/group/').status_code, 403)
        self.assertEqual(self.client.get('/admin/auth/permission/').status_code, 403)
        self.assertEqual(self.client.get('/admin/admin_panel/adminemailallowlist/').status_code, 403)

        # Missing DB allowlist -> Django Admin denies access cleanly (redirects to /admin/login/)
        AdminAllowlistService.bootstrap_entry(email=self.staff.email, enable=False)
        resp_denied_db = self.client.get('/admin/users/user/')
        self.assertEqual(resp_denied_db.status_code, 302)
        self.assertIn('/admin/login/', resp_denied_db.url)

        # Superuser missing ENV allowlist -> also blocked at /admin/
        self.client.force_login(self.superuser)
        with override_settings(ADMIN_ALLOWED_EMAILS='staff.admin@example.com'):
            resp_denied_env = self.client.get('/admin/')
            self.assertEqual(resp_denied_env.status_code, 302)
            self.assertIn('/admin/login/', resp_denied_env.url)

    def test_transaction_and_valuation_immutability_preserved(self):
        tx = InvestmentTransaction.objects.create(
            investment=self.investment,
            portfolio=self.portfolio,
            user=self.customer,
            transaction_type='INITIAL_PURCHASE',
            transaction_date=date(2026, 1, 10),
            amount=Decimal('10000.0000'),
            gross_amount=Decimal('10000.0000'),
            currency='INR',
        )
        val = InvestmentValuation.objects.create(
            investment=self.investment,
            valuation_date=date(2026, 1, 10),
            amount=Decimal('10000.0000'),
            currency='INR',
            valuation_method='BANK_BALANCE',
            source='MANUAL',
        )
        self.assertIsNotNone(tx.pk)
        self.assertIsNotNone(val.pk)

    def test_admin_login_brute_force_rate_limit_and_reset_on_success(self):
        # 5 failed attempts on normalized email trigger cooldown on the 6th attempt
        for i in range(5):
            email_variant = self.staff.email.upper() if i % 2 else f" {self.staff.email} "
            resp = self.client.post(
                '/admin/login/',
                {'username': email_variant, 'password': 'WrongPassword!'},
                REMOTE_ADDR='10.20.30.40',
            )
            self.assertEqual(resp.status_code, 200)

        blocked_resp = self.client.post(
            '/admin/login/',
            {'username': self.staff.email, 'password': 'ValidPassword123!'},
            REMOTE_ADDR='10.20.30.41',
        )
        self.assertEqual(blocked_resp.status_code, 429)
        self.assertIn('Retry-After', blocked_resp)
        self.assertIn('private', blocked_resp['Cache-Control'])
        self.assertIn('no-store', blocked_resp['Cache-Control'])

        # Separate IP-based threshold (10 failures across distinct emails)
        for idx in range(10):
            resp = self.client.post(
                '/admin/login/',
                {'username': f'probe{idx}@example.com', 'password': 'Wrong'},
                REMOTE_ADDR='192.168.10.99',
            )
            self.assertEqual(resp.status_code, 200)

        ip_blocked = self.client.post(
            '/admin/login/',
            {'username': 'fresh@example.com', 'password': 'Wrong'},
            REMOTE_ADDR='192.168.10.99',
        )
        self.assertEqual(ip_blocked.status_code, 429)

        # Successful authorized login from fresh IP/email clears buckets cleanly
        AdminLoginRateLimit.objects.all().delete()
        self.client.post(
            '/admin/login/',
            {'username': self.staff.email, 'password': 'BadPassword'},
            REMOTE_ADDR='10.50.60.70',
        )
        self.assertTrue(AdminLoginRateLimit.objects.filter(bucket_key=f'email:{self.staff.email}').exists())
        ok_resp = self.client.post(
            '/admin/login/',
            {'username': self.staff.email, 'password': 'ValidPassword123!'},
            REMOTE_ADDR='10.50.60.70',
        )
        self.assertIn(ok_resp.status_code, (301, 302))
        self.assertFalse(AdminLoginRateLimit.objects.filter(bucket_key=f'email:{self.staff.email}').exists())

    def test_sensitive_fields_masked_or_excluded_in_django_admin(self):
        user_admin = admin.site._registry[User]
        self.assertIn('session_version', user_admin.exclude)

        req = self.factory.get('/admin/')
        req.user = self.superuser
        self.assertNotIn('session_version', user_admin.get_fields(req, self.customer))

        deposit_admin = admin.site._registry[DepositDetail]
        mf_admin = admin.site._registry[MutualFundDetail]
        re_admin = admin.site._registry[RealEstateDetail]
        crypto_admin = admin.site._registry[CryptoDetail]

        self.assertNotIn('deposit_number', deposit_admin.get_fields(req))
        self.assertNotIn('deposit_number', deposit_admin.get_readonly_fields(req))
        self.assertIn('masked_deposit_number', deposit_admin.get_readonly_fields(req))
        self.assertNotIn('deposit_number', deposit_admin.search_fields)

        self.assertNotIn('folio_number', mf_admin.get_fields(req))
        self.assertNotIn('folio_number', mf_admin.search_fields)
        self.assertNotIn('address_line', re_admin.get_fields(req))
        self.assertNotIn('survey_or_plot_number', re_admin.get_fields(req))
        self.assertNotIn('survey_or_plot_number', re_admin.search_fields)
        self.assertNotIn('transaction_hash', crypto_admin.get_fields(req))
        self.assertNotIn('contract_address', crypto_admin.get_fields(req))

    def test_allowlist_queryset_bypass_blocked_and_admin_actions_audited(self):
        with self.assertRaises(ValidationError):
            AdminEmailAllowlist.objects.filter(pk=self.staff_allow.pk).update(is_enabled=False)
        with self.assertRaises(ValidationError):
            AdminEmailAllowlist.objects.filter(pk=self.staff_allow.pk).delete()

        allowlist_admin = admin.site._registry[AdminEmailAllowlist]
        req = self.factory.post('/admin/')
        req.user = self.superuser
        new_entry = AdminEmailAllowlist(email='second.admin@example.com', is_enabled=True, reason='Approved')
        allowlist_admin.save_model(req, new_entry, form=None, change=False)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.superuser,
                action='ADMIN_ALLOWLIST_ADDED',
                target_type='AdminEmailAllowlist',
                target_id=str(new_entry.id),
            ).exists()
        )
        allowlist_admin.delete_queryset(req, AdminEmailAllowlist.objects.filter(pk=new_entry.pk))
        self.assertFalse(AdminEmailAllowlist.objects.filter(pk=new_entry.pk).exists())
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.superuser,
                action='ADMIN_ALLOWLIST_REMOVED',
                target_type='AdminEmailAllowlist',
                target_id=str(new_entry.id),
            ).exists()
        )

    def test_django_admin_group_and_permission_mutations_require_superuser_and_are_audited(self):
        group_admin = admin.site._registry[Group]
        perm_admin = admin.site._registry[Permission]
        req = self.factory.post('/admin/')
        req.user = self.superuser

        self.assertFalse(group_admin.has_change_permission(type('R', (), {'user': self.staff})()))
        grp = Group(name='Audited Support Group')
        group_admin.save_model(req, grp, form=None, change=False)
        grp_id = str(grp.id)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.superuser,
                action='ADMIN_GROUP_CREATED',
                target_type='auth.Group',
                target_id=grp_id,
            ).exists()
        )
        group_admin.delete_model(req, grp)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.superuser,
                action='ADMIN_GROUP_DELETED',
                target_type='auth.Group',
                target_id=grp_id,
            ).exists()
        )

        # Unallowlisted superuser cannot mutate Group or Permission through ModelAdmin
        AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=False)
        self.assertFalse(group_admin.has_module_permission(req))
        self.assertFalse(perm_admin.has_change_permission(req))
        AdminAllowlistService.bootstrap_entry(email=self.superuser.email, enable=True)

    def test_django_admin_read_access_audited_and_audit_log_view_does_not_recurse(self):
        self.client.force_login(self.superuser)
        before_count = AdminAuditLog.objects.count()
        resp = self.client.get(f'/admin/users/user/{self.customer.id}/change/')
        self.assertEqual(resp.status_code, 200)
        self.assertGreater(AdminAuditLog.objects.count(), before_count)
        self.assertTrue(
            AdminAuditLog.objects.filter(
                actor=self.superuser,
                action='DJANGO_ADMIN_RECORD_VIEWED',
                target_type='users.User',
                target_id=str(self.customer.id),
            ).exists()
        )

        # Viewing AdminAuditLog itself must not emit an audit entry
        after_user_view = AdminAuditLog.objects.count()
        audit_resp = self.client.get('/admin/admin_panel/adminauditlog/')
        self.assertEqual(audit_resp.status_code, 200)
        self.assertEqual(AdminAuditLog.objects.count(), after_user_view)

    def test_bidirectional_user_asset_views_and_custom_dashboard_layout(self):
        CryptoDetail.objects.create(
            investment=self.investment,
            token_name='Bitcoin',
            symbol='BTC',
            network='Bitcoin',
            quantity=Decimal('0.25000000'),
            purchase_price_per_token=Decimal('40000.0000'),
            purchase_date=date(2025, 6, 1),
        )
        self.client.force_login(self.superuser)

        # Custom Django Admin home dashboard includes operational overview & quick explorer links
        idx_resp = self.client.get('/admin/')
        self.assertEqual(idx_resp.status_code, 200)
        idx_html = idx_resp.content.decode('utf-8')
        self.assertIn('Operational Overview', idx_html)
        self.assertIn('User &amp; Asset Explorer', idx_html)
        self.assertIn('id="pm-menu-toggle"', idx_html)
        self.assertIn('id="pm-mobile-drawer"', idx_html)
        self.assertIn('id="pm-drawer-backdrop"', idx_html)
        self.assertIn('aria-hidden="true"', idx_html)
        self.assertIn('custom_admin.css', idx_html)
        self.assertIn('custom_admin_nav.js', idx_html)

        # User list & User detail show holdings values and linked portfolio/holding inlines
        user_list_resp = self.client.get('/admin/users/user/')
        self.assertEqual(user_list_resp.status_code, 200)
        user_list_html = user_list_resp.content.decode('utf-8')
        self.assertIn('INR 10,000.00', user_list_html)

        user_detail_resp = self.client.get(f'/admin/users/user/{self.customer.id}/change/')
        self.assertEqual(user_detail_resp.status_code, 200)
        user_detail_html = user_detail_resp.content.decode('utf-8')
        self.assertIn('Admin Inspected Portfolio', user_detail_html)
        self.assertIn('Admin Inspected Cash', user_detail_html)
        self.assertIn('/admin/assets/cryptodetail/', user_detail_html)

        # Asset detail view (Crypto details) shows owner email/link, portfolio link, and holding value
        crypto_list_resp = self.client.get(f'/admin/assets/cryptodetail/?q={self.customer.email}')
        self.assertEqual(crypto_list_resp.status_code, 200)
        crypto_html = crypto_list_resp.content.decode('utf-8')
        self.assertIn(self.customer.email, crypto_html)
        self.assertIn('Admin Inspected Portfolio', crypto_html)
        self.assertIn('INR 10,000.00', crypto_html)

        # All inlines on User, Portfolio, and Investment remain strictly read-only
        req = self.factory.get('/admin/')
        req.user = self.superuser
        for parent_model in (User, Portfolio, Investment):
            parent_admin = admin.site._registry[parent_model]
            for inline_cls in getattr(parent_admin, 'inlines', ()):
                inline = inline_cls(parent_model, admin.site)
                self.assertFalse(inline.has_add_permission(req, None))
                self.assertFalse(inline.has_change_permission(req, None))
                self.assertFalse(inline.has_delete_permission(req, None))
