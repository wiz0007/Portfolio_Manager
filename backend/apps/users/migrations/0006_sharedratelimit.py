import uuid

import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0005_user_session_version'),
    ]

    operations = [
        migrations.CreateModel(
            name='SharedRateLimit',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('bucket_key', models.CharField(db_index=True, max_length=255, unique=True)),
                ('attempt_count', models.PositiveIntegerField(default=0)),
                ('window_started_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'shared rate limit',
                'verbose_name_plural': 'shared rate limits',
                'db_table': 'shared_rate_limits',
            },
        ),
    ]
