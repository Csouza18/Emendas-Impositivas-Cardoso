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


def pdf_com_texto(*linhas, nome="documento.pdf"):
    """Gera um PDF simples e válido com as linhas de texto informadas (para testar a leitura automática)."""
    def esc(t):
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    comandos = ["BT", "/F1 11 Tf", "14 TL", "50 800 Td"]
    for linha in linhas:
        comandos.append(f"({esc(linha)}) Tj T*")
    comandos.append("ET")
    fluxo = "\n".join(comandos).encode("latin-1")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(fluxo)).encode() + b" >>\nstream\n" + fluxo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    saida = bytearray(b"%PDF-1.4\n")
    posicoes = []
    for i, obj in enumerate(objetos, start=1):
        posicoes.append(len(saida))
        saida += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    inicio_xref = len(saida)
    saida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    for pos in posicoes:
        saida += f"{pos:010d} 00000 n \n".encode()
    saida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio_xref}\n%%EOF\n".encode()
    return SimpleUploadedFile(nome, bytes(saida), content_type="application/pdf")
