"""Testes da leitura automática de PDF (sugestão de situação)."""
from django.test import TestCase

from emendas.leitor_pdf import analisar_lei, extrair_texto, normalizar
from emendas.models import Emenda

from .utilitarios import criar_emenda, pdf, pdf_com_texto


class LeitorPdfTests(TestCase):
    def setUp(self):
        self.emenda = criar_emenda(numero="0003-2026", beneficiario="Lar São Vicente de Paulo de Cardoso")

    def test_extrai_texto_de_pdf(self):
        texto = extrair_texto(pdf_com_texto("LEI No 3.890, DE 15 DE DEZEMBRO DE 2026"))
        self.assertIn("3.890", texto)

    def test_pdf_sem_texto_retorna_vazio(self):
        self.assertEqual(extrair_texto(pdf()), "")

    def test_normaliza_acentos_e_espacos(self):
        self.assertEqual(normalizar("Lei  nº   orçamentária"), "LEI NO ORCAMENTARIA")

    def test_identifica_lei_e_mencao_a_emenda(self):
        texto = "LEI Nº 3.890, DE 15 DE DEZEMBRO DE 2026\nInclui a Emenda Impositiva nº 03 ao orçamento de 2027."
        numero, sugestao, motivo = analisar_lei(texto, self.emenda)
        self.assertEqual(numero, "3.890")
        self.assertEqual(sugestao, Emenda.Situacao.APROVADA)
        self.assertIn("menciona esta emenda", motivo)

    def test_identifica_emenda_pelo_beneficiario(self):
        texto = "LEI N° 3.890/2026 - Anexo: Lar Sao Vicente de Paulo de Cardoso - R$ 109.000,00"
        _, sugestao, motivo = analisar_lei(texto, self.emenda)
        self.assertEqual(sugestao, Emenda.Situacao.APROVADA)
        self.assertIn("menciona esta emenda", motivo)

    def test_avisa_quando_nao_encontra_a_emenda(self):
        _, sugestao, motivo = analisar_lei("LEI Nº 3.890 - Estima a receita e fixa a despesa.", self.emenda)
        self.assertEqual(sugestao, Emenda.Situacao.APROVADA)
        self.assertIn("Confira antes de aplicar", motivo)

    def test_ignora_projeto_de_lei(self):
        numero, sugestao, _ = analisar_lei("Emenda ao PROJETO DE LEI Nº 7.926/2026", self.emenda)
        self.assertEqual((numero, sugestao), ("", ""))

    def test_nao_sugere_quando_ja_esta_em_execucao(self):
        self.emenda.situacao = Emenda.Situacao.EM_EXECUCAO
        _, sugestao, _ = analisar_lei("LEI Nº 3.890 Emenda Impositiva nº 03", self.emenda)
        self.assertEqual(sugestao, "")
