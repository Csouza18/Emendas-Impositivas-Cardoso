"""Modelo de dados do MVP (EP2): Usuario, Vereador e Emenda impositiva."""
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from .validators import validar_pdf


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **campos):
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        email = self.normalize_email(email).lower()
        usuario = self.model(email=email, **campos)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_user(self, email, password=None, **campos):
        campos.setdefault("is_staff", False)
        campos.setdefault("is_superuser", False)
        return self._create_user(email, password, **campos)

    def create_superuser(self, email, password=None, **campos):
        campos.setdefault("is_staff", True)
        campos.setdefault("is_superuser", True)
        campos.setdefault("perfil", Usuario.Perfil.ADMIN)
        return self._create_user(email, password, **campos)


class Usuario(AbstractUser):
    """Servidor da Câmara que acessa a área interna. O login é feito pelo e-mail."""

    class Perfil(models.TextChoices):
        ADMIN = "admin", "Administrador"
        SERVIDOR = "servidor", "Servidor"

    username = None
    first_name = None
    last_name = None
    nome = models.CharField("nome completo", max_length=100)
    email = models.EmailField("e-mail", unique=True)
    perfil = models.CharField("perfil", max_length=10, choices=Perfil.choices, default=Perfil.SERVIDOR)
    trocar_senha = models.BooleanField("troca de senha pendente", default=False)
    tentativas_falhas = models.PositiveSmallIntegerField("tentativas de login erradas", default=0)
    bloqueado_ate = models.DateTimeField("bloqueado até", null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nome"]

    objects = UsuarioManager()

    class Meta:
        verbose_name = "usuário"
        verbose_name_plural = "usuários"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.nome} <{self.email}>"

    @property
    def eh_admin(self):
        return self.perfil == self.Perfil.ADMIN

    def esta_bloqueado(self):
        return bool(self.bloqueado_ate and self.bloqueado_ate > timezone.now())

    def get_full_name(self):
        return self.nome

    def get_short_name(self):
        return self.nome.split()[0] if self.nome else self.email


class Vereador(models.Model):
    nome = models.CharField("nome parlamentar", max_length=100, unique=True)
    ativo = models.BooleanField("ativo", default=True)

    class Meta:
        verbose_name = "vereador"
        verbose_name_plural = "vereadores"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Emenda(models.Model):
    """Emenda parlamentar impositiva à Lei Orçamentária Anual."""

    class Situacao(models.TextChoices):
        NAO_INICIADA = "naoiniciada", "Não iniciada"
        APROVADA = "aprovada", "Aprovada"
        EM_EXECUCAO = "execucao", "Em execução"
        CONCLUIDA = "concluida", "Concluída"
        IMPEDIDA = "impedida", "Impedida"

    class Area(models.TextChoices):
        SAUDE = "saude", "Saúde"
        ASSISTENCIA = "assistencia", "Assistência social"
        ESPORTE = "esporte", "Esporte"
        EDUCACAO = "educacao", "Educação"
        INFRAESTRUTURA = "infraestrutura", "Infraestrutura"
        CULTURA = "cultura", "Cultura"
        OUTRA = "outra", "Outra"

    exercicio = models.PositiveIntegerField(
        "exercício (ano da LOA)", validators=[MinValueValidator(2000), MaxValueValidator(2100)]
    )
    numero = models.CharField("número da emenda", max_length=20)
    data_apresentacao = models.DateField("data de apresentação", default=timezone.localdate)
    autores = models.ManyToManyField(Vereador, related_name="emendas", verbose_name="vereador(es) autor(es)")
    area = models.CharField("área", max_length=20, choices=Area.choices)
    beneficiario = models.CharField("beneficiário", max_length=150)
    finalidade = models.TextField("finalidade", max_length=300)
    valor = models.DecimalField(
        "valor (R$)",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"), message="Informe um valor maior que zero.")],
    )
    situacao = models.CharField(
        "situação da execução", max_length=12, choices=Situacao.choices, default=Situacao.NAO_INICIADA
    )
    projeto_pdf = models.FileField(
        "projeto da emenda (PDF)", upload_to="emendas/", blank=True, validators=[validar_pdf]
    )
    lei_pdf = models.FileField(
        "lei aprovada (PDF)", upload_to="emendas/leis/", blank=True, validators=[validar_pdf],
        help_text="Lei orçamentária aprovada com a emenda, anexada depois da votação.",
    )
    lei_numero = models.CharField("número da lei aprovada", max_length=40, blank=True)
    dotacao = models.CharField(
        "dotação orçamentária",
        max_length=160,
        blank=True,
        help_text="Classificação da despesa no orçamento (ex.: funcional programática, natureza e ficha).",
    )
    sugestao_situacao = models.CharField(
        "situação sugerida pela leitura de documento", max_length=12, choices=Situacao.choices, blank=True
    )
    sugestao_motivo = models.CharField("motivo da sugestão", max_length=300, blank=True)
    id_portal = models.PositiveIntegerField("código no portal da Câmara", null=True, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="registrado por",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="emendas_registradas",
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "emenda impositiva"
        verbose_name_plural = "emendas impositivas"
        ordering = ["exercicio", "numero"]
        constraints = [
            models.UniqueConstraint(fields=["exercicio", "numero"], name="emenda_unica_por_exercicio"),
            models.CheckConstraint(condition=models.Q(valor__gt=0), name="emenda_valor_positivo"),
        ]

    def __str__(self):
        return f"Emenda {self.numero} (LOA {self.exercicio})"

    @property
    def lista_autores(self):
        return list(self.autores.all())

    @property
    def autores_texto(self):
        return ", ".join(v.nome for v in self.autores.all())

    @property
    def coletiva(self):
        return self.autores.count() > 1

    @property
    def link_portal(self):
        if not self.id_portal:
            return ""
        return (
            "https://camaracardoso.sp.gov.br/?pag=T0RnPU9EZz1PVEU9T0dFPU9UYz1PVEE9T0dFPU9UZz1PV009="
            f"&idtipo=103&id={self.id_portal}"
        )
