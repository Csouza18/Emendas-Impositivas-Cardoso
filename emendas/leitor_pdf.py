"""Leitura automática de documentos PDF para sugerir a situação da emenda.

O sistema nunca muda a situação sozinho: ele apenas registra uma sugestão,
que um servidor confirma (Aplicar) ou descarta (Ignorar) na lista interna.
"""
import re
import unicodedata

LIMITE_PAGINAS = 300

_RE_LEI = re.compile(
    r"(?<!PROJETO DE )\bLEI\s+(?:MUNICIPAL\s+|COMPLEMENTAR\s+|ORCAMENTARIA\s+)?N\s*[O0º°.]*\s*[º°]?\s*(\d{1,2}\.?\d{3}(?:/\d{2,4})?)",
    re.IGNORECASE,
)


def normalizar(texto):
    """Remove acentos, junta espaços e passa para maiúsculas, para comparar textos."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", sem_acento).upper()


def extrair_texto(arquivo):
    """Extrai o texto de um PDF (arquivo aberto ou FieldFile). Retorna "" se não conseguir ler."""
    try:
        from pypdf import PdfReader

        arquivo.seek(0)
        leitor = PdfReader(arquivo)
        partes = []
        for pagina in leitor.pages[:LIMITE_PAGINAS]:
            partes.append(pagina.extract_text() or "")
        return "\n".join(partes)
    except Exception:  # PDF protegido, corrompido ou só com imagem
        return ""
    finally:
        try:
            arquivo.seek(0)
        except Exception:
            pass


def _variacoes_numero(numero):
    """'0003-2026' -> padrões que costumam aparecer nos documentos (nº 03, 0003/2026...)."""
    partes = re.split(r"[-/]", numero or "")
    if not partes or not partes[0].isdigit():
        return []
    n = int(partes[0])
    ano = partes[1] if len(partes) > 1 else ""
    padroes = [rf"EMENDAS?\s+(?:PARLAMENTAR(?:ES)?\s+)?IMPOSITIVAS?\s+N\s*[O0º°.]*\s*[º°]?\s*0*{n}\b"]
    if ano:
        padroes.append(rf"\b0*{n}\s*[-/]\s*{ano}\b")
    return padroes


def menciona_emenda(texto_normalizado, emenda):
    for padrao in _variacoes_numero(emenda.numero):
        if re.search(padrao, texto_normalizado):
            return True
    beneficiario = normalizar(emenda.beneficiario)
    return len(beneficiario) >= 10 and beneficiario in texto_normalizado


def analisar_lei(texto, emenda):
    """Analisa o texto da lei e devolve (numero_da_lei, sugestao, motivo)."""
    if not texto.strip():
        return "", "", (
            "Não foi possível ler o texto do PDF da lei (pode ser um documento digitalizado como imagem). "
            "Confira o documento e atualize a situação manualmente."
        )
    normalizado = normalizar(texto)
    achado = _RE_LEI.search(normalizado)
    if not achado:
        return "", "", "Não identifiquei o número de uma lei no PDF. Confira se o arquivo anexado é a lei aprovada."
    numero_lei = achado.group(1)
    if menciona_emenda(normalizado, emenda):
        motivo = f"Lei nº {numero_lei} identificada e o documento menciona esta emenda."
    else:
        motivo = (
            f"Lei nº {numero_lei} identificada, mas não encontrei menção direta a esta emenda no texto. "
            "Confira antes de aplicar."
        )
    sugestao = "aprovada" if emenda.situacao == "naoiniciada" else ""
    return numero_lei, sugestao, motivo
