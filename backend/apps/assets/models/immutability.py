"""Shared queryset and manager protections for append-only financial ledger tables."""
from django.core.exceptions import ValidationError
from django.db import models


class ImmutableFinancialQuerySet(models.QuerySet):
    """Prevent silent queryset-level updates or deletes on immutable financial records."""

    def update(self, **kwargs):
        raise ValidationError(
            f"{self.model._meta.verbose_name.title()} records are immutable and cannot be updated in bulk."
        )

    def delete(self):
        raise ValidationError(
            f"{self.model._meta.verbose_name.title()} records are immutable and cannot be deleted."
        )

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError(
            f"{self.model._meta.verbose_name.title()} records are immutable and cannot be bulk updated."
        )


class ImmutableFinancialManager(models.Manager):
    """Manager enforcing model validation on creation while blocking bulk mutations."""

    def get_queryset(self):
        return ImmutableFinancialQuerySet(self.model, using=self._db)

    def bulk_create(self, objs, *args, **kwargs):
        if kwargs.get('update_conflicts') or kwargs.get('ignore_conflicts'):
            raise ValidationError(
                f"{self.model._meta.verbose_name.title()} bulk_create cannot ignore conflicts or overwrite existing rows."
            )
        obj_list = list(objs)
        for obj in obj_list:
            if hasattr(obj, '_prepare_immutable_insert'):
                obj._prepare_immutable_insert()
            obj.full_clean()
        return super().bulk_create(obj_list, *args, **kwargs)
