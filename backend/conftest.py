import pytest


def pytest_collection_modifyitems(items):
    """
    Ensure all tests marked with django_db have access to all configured databases
    ('default' and 'market_data') in the two-database architecture, while preserving
    any explicit marker options like transaction=True.
    """
    for item in items:
        django_db_marker = item.get_closest_marker('django_db')
        if django_db_marker is not None:
            transaction = django_db_marker.kwargs.get('transaction', False)
            serialized_rollback = django_db_marker.kwargs.get('serialized_rollback', False)
            item.add_marker(
                pytest.mark.django_db(
                    transaction=transaction,
                    databases=['default', 'market_data'],
                    serialized_rollback=serialized_rollback,
                )
            )


@pytest.fixture(autouse=True, scope='session')
def _allow_django_flush_in_test_transactions():
    """
    Allow Django TransactionTestCase._fixture_teardown (sqlflush TRUNCATE) across
    test_* databases without weakening runtime or test-body audit truncate blocks.
    """
    from django.db import connection, connections
    from django.test import TransactionTestCase

    orig_teardown = TransactionTestCase._fixture_teardown

    def _wrapped_teardown(self, *args, **kwargs):
        if connection.vendor == 'postgresql':
            with connections['default'].cursor() as cursor:
                cursor.execute("SET portfoliomanager.allow_test_truncate = 'on'")
        try:
            return orig_teardown(self, *args, **kwargs)
        finally:
            if connection.vendor == 'postgresql':
                with connections['default'].cursor() as cursor:
                    cursor.execute("RESET portfoliomanager.allow_test_truncate")

    TransactionTestCase._fixture_teardown = _wrapped_teardown
    yield
    TransactionTestCase._fixture_teardown = orig_teardown
