"""Testes unitários dos formulários (validação no servidor - RNF02)."""
from decimal import Decimal

from django.test import TestCase

from emendas.forms import AtualizarEmendaForm, EmendaForm, UsuarioCriarForm, converter_valor

from .utilitarios import criar_emenda, criar_usuario, criar_vereador


class ConverterValorTests(TestCase):
    def test_formatos_aceitos(self):
        self.assertEqual(converter_valor("15.000,00"), Decimal("15000.00"))
        self.assertEqual(converter_valor("R$ 38.909,14"), Decimal("38909.14"))
        self.assertEqual(converter_valor("1500.5"), Decimal("1500.50"))

    def test_valor_zero_ou_invalido(self):
        for texto in ["0,00", "-10", "abc", ""]:
            with self.subTest(texto=texto), self.assertRaises(Exception):
                converter_valor(texto)


class EmendaFormTests(TestCase):
    def setUp(self):
        self.vereador = criar_vereador()

    def dados(self, **extra):
        base = {"exercicio": 2027, "numero": "0010-2026", "autores": [self.vereador.pk], "valor": "15.000,00",
                "area": "saude", "beneficiario": "UBS Teste", "finalidade": "Compra de equipamentos", "situacao": "naoiniciada"}
        base.update(extra)
        return base

    def test_formulario_valido(self):
        form = EmendaForm(self.dados())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["valor"], Decimal("15000.00"))

    def test_valor_zero(self):
        form = EmendaForm(self.dados(valor="0,00"))
        self.assertFalse(form.is_valid())
        self.assertIn("Informe um valor maior que zero.", form.errors["valor"])

    def test_sem_autor(self):
        form = EmendaForm(self.dados(autores=[]))
        self.assertFalse(form.is_valid())
        self.assertIn("Marque pelo menos um vereador autor.", form.errors["autores"])

    def test_numero_repetido_no_mesmo_exercicio(self):
        criar_emenda("0010-2026")
        form = EmendaForm(self.dados())
        self.assertFalse(form.is_valid())
        self.assertIn("Esta emenda já está cadastrada neste exercício.", form.errors["numero"])

    def test_situacao_fora_da_lista(self):
        form = EmendaForm(self.dados(situacao="arquivada"))
        self.assertFalse(form.is_valid())
        self.assertIn("situacao", form.errors)


class AtualizarEmendaFormTests(TestCase):
    def test_valor_opcional(self):
        form = AtualizarEmendaForm({"situacao": "execucao", "valor": ""})
        self.assertTrue(form.is_valid())
        self.assertIsNone(form.cleaned_data["valor"])


class UsuarioCriarFormTests(TestCase):
    def dados(self, **extra):
        base = {"nome": "Joana Servidora", "email": "joana@teste.com", "perfil": "servidor", "senha1": "Cardoso#2027", "senha2": "Cardoso#2027"}
        base.update(extra)
        return base

    def test_cria_com_senha_provisoria(self):
        form = UsuarioCriarForm(self.dados())
        self.assertTrue(form.is_valid(), form.errors)
        usuario = form.save()
        self.assertTrue(usuario.trocar_senha)
        self.assertTrue(usuario.check_password("Cardoso#2027"))

    def test_senhas_diferentes(self):
        form = UsuarioCriarForm(self.dados(senha2="Outra#2027"))
        self.assertFalse(form.is_valid())
        self.assertIn("As senhas não conferem.", form.errors["senha2"])

    def test_senha_curta_ou_numerica(self):
        for senha in ["abc12", "12345678901"]:
            with self.subTest(senha=senha):
                form = UsuarioCriarForm(self.dados(senha1=senha, senha2=senha))
                self.assertFalse(form.is_valid())
                self.assertIn("senha1", form.errors)

    def test_email_repetido(self):
        criar_usuario(email="joana@teste.com")
        form = UsuarioCriarForm(self.dados(email="JOANA@teste.com"))
        self.assertFalse(form.is_valid())
        self.assertIn("Já existe um usuário com este e-mail.", form.errors["email"])
