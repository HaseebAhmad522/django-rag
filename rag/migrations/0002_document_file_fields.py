from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("rag", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="document",
            name="file",
            field=models.FileField(blank=True, null=True, upload_to="documents/"),
        ),
        migrations.AddField(
            model_name="document",
            name="file_type",
            field=models.CharField(
                blank=True,
                choices=[("pdf", "PDF"), ("txt", "Text"), ("csv", "CSV")],
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="document",
            name="content",
            field=models.TextField(help_text="Text extracted from the uploaded file"),
        ),
        migrations.AlterField(
            model_name="document",
            name="source",
            field=models.CharField(
                blank=True,
                help_text="Original uploaded filename",
                max_length=512,
            ),
        ),
    ]
