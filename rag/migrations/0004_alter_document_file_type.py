from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("rag", "0003_alter_document_file_type"),
    ]

    operations = [
        migrations.AlterField(
            model_name="document",
            name="file_type",
            field=models.CharField(
                blank=True,
                help_text="File extension label, e.g. pdf, docx, txt",
                max_length=32,
            ),
        ),
    ]
