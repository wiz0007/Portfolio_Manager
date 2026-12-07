"""Add PostgreSQL BEFORE UPDATE/DELETE immutability trigger on admin_audit_logs."""
from django.db import migrations


def add_audit_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql' or schema_editor.connection.alias != 'default':
        return
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_admin_audit_log_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'admin_audit_logs is append-only; updates and deletes are not permitted';
        END;
        $$ LANGUAGE plpgsql;
        """,
        params=None,
    )
    schema_editor.execute(
        "DROP TRIGGER IF EXISTS admin_audit_logs_immutable ON admin_audit_logs;",
        params=None,
    )
    schema_editor.execute(
        """
        CREATE TRIGGER admin_audit_logs_immutable
        BEFORE UPDATE OR DELETE ON admin_audit_logs
        FOR EACH ROW EXECUTE FUNCTION prevent_admin_audit_log_mutation();
        """,
        params=None,
    )


def remove_audit_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql' or schema_editor.connection.alias != 'default':
        return
    schema_editor.execute(
        "DROP TRIGGER IF EXISTS admin_audit_logs_immutable ON admin_audit_logs;",
        params=None,
    )
    schema_editor.execute(
        "DROP FUNCTION IF EXISTS prevent_admin_audit_log_mutation();",
        params=None,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('admin_panel', '0003_adminloginratelimit'),
    ]

    operations = [
        migrations.RunPython(add_audit_trigger, remove_audit_trigger),
    ]
