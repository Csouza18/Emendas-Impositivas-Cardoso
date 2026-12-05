"""Fábricas simples para os testes."""
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile

from emendas.models import Emenda, Usuario, Vereador

PDF_MINIMO = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
SENHA = "Cardoso#2027"


def pdf(nome="projeto.pdf", conteudo=PDF_MINIMO):
    return SimpleUploadedFile(nome, conteudo, content_type="application/pdf")


def criar_vereador(nome="Vereador Teste"):
    return Vereador.objects.get_or_create(nome=nome)[0]


def criar_emenda(numero="0001-2026", autores=None, valor="1000.00", situacao=Emenda.Situacao.NAO_INICIADA, **campos):
    emenda = Emenda.objects.create(
        exercicio=campos.pop("exercicio", 2027),
        numero=numero,
        valor=Decimal(valor),
        area=campos.pop("area", Emenda.Area.SAUDE),
        beneficiario=campos.pop("beneficiario", "UBS Teste"),
        finalidade=campos.pop("finalidade", "Compra de equipamentos"),
        situacao=situacao,
        **campos,
    )
    emenda.autores.set(autores or [criar_vereador()])
    return emenda


def criar_usuario(email="servidor@teste.com", perfil=Usuario.Perfil.SERVIDOR, senha=SENHA, **campos):
    return Usuario.objects.create_user(email=email, password=senha, nome=campos.pop("nome", "Servidor Teste"), perfil=perfil, **campos)
