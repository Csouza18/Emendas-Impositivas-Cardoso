"""Testes unitários do modelo de dados e das validações."""
import tempfile
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase, override_settings

from emendas.models import Emenda, Usuario
from emendas.templatetags.formatos import brl
from emendas.validators import validar_pdf

from .utilitarios import SENHA, criar_emenda, criar_usuario, criar_vereador, pdf


class FormatoMoedaTests(SimpleTestCase):
    def test_formata_valor_em_reais(self):
        self.assertEqual(brl(Decimal("38909.14")), "R$ 38.909,14")
        self.assertEqual(brl(Decimal("109000")), "R$ 109.000,00")
        self.assertEqual(brl(Decimal("0.5")), "R$ 0,50")

    def test_valor_vazio(self):
        self.assertEqual(brl(None), "Não informado")


@override_settings(LIMITE_PDF_MB=1)
class ValidadorPdfTests(SimpleTestCase):
    def test_aceita_pdf_valido(self):
        validar_pdf(pdf())

    def test_recusa_extensao_diferente(self):
        with self.assertRaisesMessage(ValidationError, "formato PDF"):
            validar_pdf(pdf("projeto.docx"))

    def test_recusa_arquivo_que_nao_e_pdf(self):
        with self.assertRaisesMessage(ValidationError, "não é um PDF válido"):
            validar_pdf(pdf("falso.pdf", b"isto nao e um pdf"))

    def test_recusa_arquivo_acima_do_limite(self):
        grande = pdf("grande.pdf", b"%PDF-" + b"0" * (1024 * 1024 + 10))
        with self.assertRaisesMessage(ValidationError, "O limite é 1 MB"):
            validar_pdf(grande)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class EmendaModelTests(TestCase):
    def test_valor_zero_e_invalido(self):
        emenda = Emenda(exercicio=2027, numero="0099-2026", valor=Decimal("0"), area="saude", beneficiario="X", finalidade="Y")
        with self.assertRaises(ValidationError) as erro:
            emenda.full_clean()
        self.assertIn("valor", erro.exception.message_dict)

    def test_banco_recusa_valor_negativo(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Emenda.objects.create(exercicio=2027, numero="0098-2026", valor=Decimal("-1"), area="saude", beneficiario="X", finalidade="Y")

    def test_numero_unico_por_exercicio(self):
        criar_emenda("0001-2026")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Emenda.objects.create(exercicio=2027, numero="0001-2026", valor=Decimal("10"), area="saude", beneficiario="X", finalidade="Y")

    def test_mesmo_numero_em_outro_exercicio_e_permitido(self):
        criar_emenda("0001-2026", exercicio=2027)
        criar_emenda("0001-2026", exercicio=2028)
        self.assertEqual(Emenda.objects.count(), 2)

    def test_situacao_padrao_e_nao_iniciada(self):
        self.assertEqual(criar_emenda().situacao, Emenda.Situacao.NAO_INICIADA)

    def test_autoria_coletiva(self):
        a, b = criar_vereador("Vereador A"), criar_vereador("Vereador B")
        emenda = criar_emenda(autores=[a, b])
        self.assertTrue(emenda.coletiva)
        self.assertEqual(emenda.autores_texto, "Vereador A, Vereador B")

    def test_link_do_portal(self):
        self.assertIn("id=374", criar_emenda(id_portal=374).link_portal)
        self.assertEqual(criar_emenda("0002-2026").link_portal, "")


class UsuarioModelTests(TestCase):
    def test_senha_guardada_como_hash_pbkdf2(self):
        usuario = criar_usuario()
        self.assertNotEqual(usuario.password, SENHA)
        self.assertTrue(usuario.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(usuario.check_password(SENHA))

    def test_email_normalizado_em_minusculas(self):
        self.assertEqual(criar_usuario(email="Servidor@Teste.COM").email, "servidor@teste.com")

    def test_email_unico(self):
        criar_usuario()
        with self.assertRaises(IntegrityError), transaction.atomic():
            criar_usuario()

    def test_perfil_administrador(self):
        self.assertTrue(criar_usuario(perfil=Usuario.Perfil.ADMIN).eh_admin)
        self.assertFalse(criar_usuario(email="b@teste.com").eh_admin)
