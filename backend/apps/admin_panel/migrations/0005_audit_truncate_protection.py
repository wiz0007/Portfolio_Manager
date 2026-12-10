from django.db import migrations


def _add_truncate_protection(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql' or schema_editor.connection.alias != 'default':
        return
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_admin_audit_log_truncate()
        RETURNS trigger AS $$
        BEGIN
            IF starts_with(current_database(), 'test_')
               AND COALESCE(current_setting('portfoliomanager.allow_test_truncate', true), '') = 'on' THEN
                RETURN NULL;
            END IF;
            RAISE EXCEPTION 'admin_audit_logs is append-only and cannot be truncated.';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        DROP TRIGGER IF EXISTS admin_audit_logs_prevent_truncate ON admin_audit_logs;
        CREATE TRIGGER admin_audit_logs_prevent_truncate
        BEFORE TRUNCATE ON admin_audit_logs
        FOR EACH STATEMENT
        EXECUTE FUNCTION prevent_admin_audit_log_truncate();
        """
    )


def _drop_truncate_protection(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql' or schema_editor.connection.alias != 'default':
        return
    schema_editor.execute(
        "DROP TRIGGER IF EXISTS admin_audit_logs_prevent_truncate ON admin_audit_logs;"
    )
    schema_editor.execute(
        "DROP FUNCTION IF EXISTS prevent_admin_audit_log_truncate();"
    )


class Migration(migrations.Migration):

    dependencies = [
        ('admin_panel', '0004_audit_log_immutability_trigger'),
    ]

    operations = [
        migrations.RunPython(_add_truncate_protection, _drop_truncate_protection),
    ]
