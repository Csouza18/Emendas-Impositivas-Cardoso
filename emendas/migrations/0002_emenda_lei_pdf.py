import emendas.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("emendas", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="emenda",
            name="lei_pdf",
            field=models.FileField(
                blank=True,
                help_text="Lei orçamentária aprovada com a emenda, anexada depois da votação.",
                upload_to="emendas/leis/",
                validators=[emendas.validators.validar_pdf],
                verbose_name="lei aprovada (PDF)",
            ),
        ),
    ]
