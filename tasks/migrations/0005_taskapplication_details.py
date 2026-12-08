from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tasks", "0004_alter_task_status"),
    ]

    operations = [
        migrations.AddField(
            model_name="taskapplication",
            name="message",
            field=models.TextField(blank=True, default="", max_length=1000),
        ),
        migrations.AddField(
            model_name="taskapplication",
            name="availability",
            field=models.CharField(blank=True, default="", max_length=160),
        ),
    ]
