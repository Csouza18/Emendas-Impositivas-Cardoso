"""Validações reutilizáveis do sistema."""
from django.conf import settings
from django.core.exceptions import ValidationError


def validar_pdf(arquivo):
    """Aceita apenas arquivos PDF verdadeiros e dentro do limite de tamanho."""
    if not arquivo:
        return
    nome = (getattr(arquivo, "name", "") or "").lower()
    if not nome.endswith(".pdf"):
        raise ValidationError("Envie um arquivo no formato PDF.", code="pdf_extensao")
    limite = settings.LIMITE_PDF_MB * 1024 * 1024
    if arquivo.size > limite:
        raise ValidationError(
            "O arquivo tem %(tamanho).1f MB. O limite é %(limite)d MB.",
            code="pdf_tamanho",
            params={"tamanho": arquivo.size / 1048576, "limite": settings.LIMITE_PDF_MB},
        )
    try:
        posicao = arquivo.tell()
        arquivo.seek(0)
        cabecalho = arquivo.read(5)
        arquivo.seek(posicao)
    except (OSError, ValueError):
        return
    if cabecalho != b"%PDF-":
        raise ValidationError("O arquivo enviado não é um PDF válido.", code="pdf_invalido")
