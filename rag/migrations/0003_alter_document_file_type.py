from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("rag", "0002_document_file_fields"),
    ]

    operations = [
        migrations.AlterField(
            model_name="document",
            name="file_type",
            field=models.CharField(
                blank=True,
                choices=[
                    ("pdf", "PDF"),
                    ("txt", "Text"),
                    ("csv", "CSV"),
                    ("docx", "Word"),
                ],
                max_length=10,
            ),
        ),
    ]
