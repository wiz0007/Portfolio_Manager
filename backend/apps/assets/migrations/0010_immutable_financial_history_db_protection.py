from django.db import migrations, models


def _add_financial_db_protections(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql' or schema_editor.connection.alias != 'default':
        return

    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_financial_ledger_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Financial ledger record is immutable and cannot be modified or deleted.';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_financial_ledger_truncate()
        RETURNS trigger AS $$
        BEGIN
            IF starts_with(current_database(), 'test_')
               AND COALESCE(current_setting('portfoliomanager.allow_test_truncate', true), '') = 'on' THEN
                RETURN NULL;
            END IF;
            RAISE EXCEPTION 'Financial ledger table is immutable and cannot be truncated.';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION validate_investment_transaction_insert()
        RETURNS trigger AS $$
        DECLARE
            inv_port_id uuid;
            inv_user_id uuid;
            orig_inv_id uuid;
            orig_port_id uuid;
            orig_user_id uuid;
            orig_rev_id uuid;
        BEGIN
            SELECT portfolio_id, user_id INTO inv_port_id, inv_user_id
            FROM investments
            WHERE id = NEW.investment_id;

            IF inv_port_id IS NULL THEN
                RAISE EXCEPTION 'Referenced investment does not exist.';
            END IF;
            IF NEW.portfolio_id <> inv_port_id OR NEW.user_id <> inv_user_id THEN
                RAISE EXCEPTION 'Transaction portfolio and user must match investment owner and portfolio.';
            END IF;

            IF NEW.reversal_of_id IS NOT NULL THEN
                SELECT investment_id, portfolio_id, user_id, reversal_of_id
                INTO orig_inv_id, orig_port_id, orig_user_id, orig_rev_id
                FROM investment_transactions
                WHERE id = NEW.reversal_of_id;

                IF orig_inv_id IS NULL THEN
                    RAISE EXCEPTION 'Original transaction for reversal does not exist.';
                END IF;
                IF orig_rev_id IS NOT NULL THEN
                    RAISE EXCEPTION 'Cannot reverse a transaction that is itself a reversal.';
                END IF;
                IF orig_inv_id <> NEW.investment_id OR orig_port_id <> NEW.portfolio_id OR orig_user_id <> NEW.user_id THEN
                    RAISE EXCEPTION 'Reversal must belong to the same investment, portfolio, and user as the original transaction.';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        CREATE OR REPLACE FUNCTION validate_idempotency_key_ownership()
        RETURNS trigger AS $$
        DECLARE
            inv_user_id uuid;
        BEGIN
            SELECT user_id INTO inv_user_id FROM investments WHERE id = NEW.investment_id;
            IF inv_user_id IS NULL OR inv_user_id <> NEW.user_id THEN
                RAISE EXCEPTION 'Idempotency record investment must belong to the same user.';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    for tbl in ('investment_transactions', 'investment_valuations'):
        schema_editor.execute(
            f"""
            DROP TRIGGER IF EXISTS {tbl}_prevent_mutation ON {tbl};
            CREATE TRIGGER {tbl}_prevent_mutation
            BEFORE UPDATE OR DELETE ON {tbl}
            FOR EACH ROW
            EXECUTE FUNCTION prevent_financial_ledger_mutation();
            """
        )
        schema_editor.execute(
            f"""
            DROP TRIGGER IF EXISTS {tbl}_prevent_truncate ON {tbl};
            CREATE TRIGGER {tbl}_prevent_truncate
            BEFORE TRUNCATE ON {tbl}
            FOR EACH STATEMENT
            EXECUTE FUNCTION prevent_financial_ledger_truncate();
            """
        )

    schema_editor.execute(
        """
        DROP TRIGGER IF EXISTS investment_transactions_validate_insert ON investment_transactions;
        CREATE TRIGGER investment_transactions_validate_insert
        BEFORE INSERT ON investment_transactions
        FOR EACH ROW
        EXECUTE FUNCTION validate_investment_transaction_insert();
        """
    )
    schema_editor.execute(
        """
        DROP TRIGGER IF EXISTS transaction_idempotency_records_validate_owner ON transaction_idempotency_records;
        CREATE TRIGGER transaction_idempotency_records_validate_owner
        BEFORE INSERT OR UPDATE ON transaction_idempotency_records
        FOR EACH ROW
        EXECUTE FUNCTION validate_idempotency_key_ownership();
        """
    )


def _drop_financial_db_protections(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql' or schema_editor.connection.alias != 'default':
        return

    schema_editor.execute(
        "DROP TRIGGER IF EXISTS transaction_idempotency_records_validate_owner ON transaction_idempotency_records;"
    )
    schema_editor.execute(
        "DROP TRIGGER IF EXISTS investment_transactions_validate_insert ON investment_transactions;"
    )
    for tbl in ('investment_transactions', 'investment_valuations'):
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {tbl}_prevent_truncate ON {tbl};")
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {tbl}_prevent_mutation ON {tbl};")

    schema_editor.execute("DROP FUNCTION IF EXISTS validate_idempotency_key_ownership();")
    schema_editor.execute("DROP FUNCTION IF EXISTS validate_investment_transaction_insert();")
    schema_editor.execute("DROP FUNCTION IF EXISTS prevent_financial_ledger_truncate();")
    schema_editor.execute("DROP FUNCTION IF EXISTS prevent_financial_ledger_mutation();")


class Migration(migrations.Migration):

    dependencies = [
        ('assets', '0009_investment_acquisition_date_investment_closed_date_and_more'),
    ]

    operations = [
        migrations.AddConstraint(
            model_name='investmenttransaction',
            constraint=models.CheckConstraint(condition=models.Q(('amount__gte', 0)), name='inv_tx_amount_non_negative'),
        ),
        migrations.AddConstraint(
            model_name='investmenttransaction',
            constraint=models.CheckConstraint(
                condition=models.Q(('gross_amount__isnull', True), ('gross_amount__gte', 0), _connector='OR'),
                name='inv_tx_gross_non_negative',
            ),
        ),
        migrations.AddConstraint(
            model_name='investmenttransaction',
            constraint=models.CheckConstraint(condition=models.Q(('fees__gte', 0)), name='inv_tx_fees_non_negative'),
        ),
        migrations.AddConstraint(
            model_name='investmenttransaction',
            constraint=models.CheckConstraint(condition=models.Q(('taxes__gte', 0)), name='inv_tx_taxes_non_negative'),
        ),
        migrations.AddConstraint(
            model_name='investmenttransaction',
            constraint=models.CheckConstraint(condition=models.Q(('units__gte', 0)), name='inv_tx_units_non_negative'),
        ),
        migrations.AddConstraint(
            model_name='investmenttransaction',
            constraint=models.CheckConstraint(condition=models.Q(('price_per_unit__gte', 0)), name='inv_tx_price_non_negative'),
        ),
        migrations.AddConstraint(
            model_name='investmentvaluation',
            constraint=models.CheckConstraint(condition=models.Q(('amount__gte', 0)), name='inv_val_amount_non_negative'),
        ),
        migrations.RunPython(_add_financial_db_protections, _drop_financial_db_protections),
    ]
