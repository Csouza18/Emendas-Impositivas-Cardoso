import decimal

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
import emendas.models
import emendas.validators
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="Vereador",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nome", models.CharField(max_length=100, unique=True, verbose_name="nome parlamentar")),
                ("ativo", models.BooleanField(default=True, verbose_name="ativo")),
            ],
            options={
                "verbose_name": "vereador",
                "verbose_name_plural": "vereadores",
                "ordering": ["nome"],
            },
        ),
        migrations.CreateModel(
            name="Usuario",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("password", models.CharField(max_length=128, verbose_name="password")),
                ("last_login", models.DateTimeField(blank=True, null=True, verbose_name="last login")),
                ("is_superuser", models.BooleanField(default=False, help_text="Designates that this user has all permissions without explicitly assigning them.", verbose_name="superuser status")),
                ("is_staff", models.BooleanField(default=False, help_text="Designates whether the user can log into this admin site.", verbose_name="staff status")),
                ("is_active", models.BooleanField(default=True, help_text="Designates whether this user should be treated as active. Unselect this instead of deleting accounts.", verbose_name="active")),
                ("date_joined", models.DateTimeField(default=django.utils.timezone.now, verbose_name="date joined")),
                ("nome", models.CharField(max_length=100, verbose_name="nome completo")),
                ("email", models.EmailField(max_length=254, unique=True, verbose_name="e-mail")),
                ("perfil", models.CharField(choices=[("admin", "Administrador"), ("servidor", "Servidor")], default="servidor", max_length=10, verbose_name="perfil")),
                ("trocar_senha", models.BooleanField(default=False, verbose_name="troca de senha pendente")),
                ("tentativas_falhas", models.PositiveSmallIntegerField(default=0, verbose_name="tentativas de login erradas")),
                ("bloqueado_ate", models.DateTimeField(blank=True, null=True, verbose_name="bloqueado até")),
                ("groups", models.ManyToManyField(blank=True, help_text="The groups this user belongs to. A user will get all permissions granted to each of their groups.", related_name="user_set", related_query_name="user", to="auth.group", verbose_name="groups")),
                ("user_permissions", models.ManyToManyField(blank=True, help_text="Specific permissions for this user.", related_name="user_set", related_query_name="user", to="auth.permission", verbose_name="user permissions")),
            ],
            options={
                "verbose_name": "usuário",
                "verbose_name_plural": "usuários",
                "ordering": ["nome"],
            },
            managers=[
                ("objects", emendas.models.UsuarioManager()),
            ],
        ),
        migrations.CreateModel(
            name="Emenda",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("exercicio", models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(2000), django.core.validators.MaxValueValidator(2100)], verbose_name="exercício (ano da LOA)")),
                ("numero", models.CharField(max_length=20, verbose_name="número da emenda")),
                ("data_apresentacao", models.DateField(default=django.utils.timezone.localdate, verbose_name="data de apresentação")),
                ("area", models.CharField(choices=[("saude", "Saúde"), ("assistencia", "Assistência social"), ("esporte", "Esporte"), ("educacao", "Educação"), ("infraestrutura", "Infraestrutura"), ("cultura", "Cultura"), ("outra", "Outra")], max_length=20, verbose_name="área")),
                ("beneficiario", models.CharField(max_length=150, verbose_name="beneficiário")),
                ("finalidade", models.TextField(max_length=300, verbose_name="finalidade")),
                ("valor", models.DecimalField(decimal_places=2, max_digits=12, validators=[django.core.validators.MinValueValidator(decimal.Decimal("0.01"), message="Informe um valor maior que zero.")], verbose_name="valor (R$)")),
                ("situacao", models.CharField(choices=[("naoiniciada", "Não iniciada"), ("execucao", "Em execução"), ("concluida", "Concluída"), ("impedida", "Impedida")], default="naoiniciada", max_length=12, verbose_name="situação da execução")),
                ("projeto_pdf", models.FileField(blank=True, upload_to="emendas/", validators=[emendas.validators.validar_pdf], verbose_name="projeto da emenda (PDF)")),
                ("id_portal", models.PositiveIntegerField(blank=True, null=True, verbose_name="código no portal da Câmara")),
                ("criado_em", models.DateTimeField(auto_now_add=True, verbose_name="criado em")),
                ("atualizado_em", models.DateTimeField(auto_now=True, verbose_name="atualizado em")),
                ("registrado_por", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="emendas_registradas", to=settings.AUTH_USER_MODEL, verbose_name="registrado por")),
                ("autores", models.ManyToManyField(related_name="emendas", to="emendas.vereador", verbose_name="vereador(es) autor(es)")),
            ],
            options={
                "verbose_name": "emenda impositiva",
                "verbose_name_plural": "emendas impositivas",
                "ordering": ["exercicio", "numero"],
                "constraints": [
                    models.UniqueConstraint(fields=("exercicio", "numero"), name="emenda_unica_por_exercicio"),
                    models.CheckConstraint(condition=models.Q(("valor__gt", 0)), name="emenda_valor_positivo"),
                ],
            },
        ),
    ]
