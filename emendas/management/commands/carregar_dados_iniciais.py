"""Carrega os vereadores e as 9 emendas impositivas reais (LOA 2027) com seus PDFs.

Uso: python manage.py carregar_dados_iniciais [--com-usuarios-demo]
Pode ser executado mais de uma vez: registros existentes não são duplicados.
"""
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand

from emendas.models import Emenda, Usuario, Vereador

PASTA_PDFS = Path(settings.BASE_DIR) / "dados_iniciais" / "pdfs"

VEREADORES = [
    "Alex Mendes Borges", "Antonio Carlos Pinheiro Parpinelli", "Fagner Bruno Aguiar Alves",
    "Leandro de Almeida Donato", "Marcio Antonio da Silva", "Marta Cristina de Assunção",
    "Paulo César Prioto Ramos", "Ricardo Alexandre Pansani", "Rogério Pinheiro da Silva",
]

MOBILIARIO = "Aquisição de mobiliário e equipamentos para a unidade de saúde"

# Fonte: portal da Câmara Municipal de Cardoso e documentos oficiais das emendas
# apresentadas em 08/10/2026 ao Projeto de Lei nº 79/2026 (LOA - exercício 2027).
EMENDAS = [
    ("0001-2026", ["Leandro de Almeida Donato"], "38909.14", "saude", "UBS de Vila Alves", MOBILIARIO, 360),
    ("0002-2026", ["Antonio Carlos Pinheiro Parpinelli"], "42259.74", "saude", "ESF São João do Marinheiro", MOBILIARIO, 367),
    ("0003-2026", ["Paulo César Prioto Ramos", "Marcio Antonio da Silva", "Marta Cristina de Assunção",
                   "Ricardo Alexandre Pansani", "Alex Mendes Borges", "Leandro de Almeida Donato"],
     "109000.00", "assistencia", "Lar São Vicente de Paulo de Cardoso",
     "Transferência de capital para máquina de lavar roupas industrial e extrator/centrífuga industrial (Termo de Fomento)", 368),
    ("0004-2026", ["Marcio Antonio da Silva"], "21129.87", "saude", "UBS de Vila Progresso", MOBILIARIO, 369),
    ("0005-2026", ["Fagner Bruno Aguiar Alves", "Rogério Pinheiro da Silva"], "56389.61", "saude", "ESF de Vila Urias de Paula", MOBILIARIO, 370),
    ("0006-2026", ["Rogério Pinheiro da Silva", "Fagner Bruno Aguiar Alves"], "28129.87", "esporte",
     "Atividades esportivas do Município (categorias de base)", "Aquisição de materiais e itens esportivos", 371),
    ("0007-2026", ["Marta Cristina de Assunção"], "21129.87", "saude", 'Centro de Saúde II "Dr. Danilo A. V. de Medeiros"', MOBILIARIO, 372),
    ("0008-2026", ["Ricardo Alexandre Pansani"], "21129.87", "saude",
     "Laboratório de Análises Clínicas Municipal, ESFs e demais unidades de saúde", "Aquisição de mobiliário e equipamentos de saúde", 373),
    ("0009-2026", ["Paulo César Prioto Ramos", "Alex Mendes Borges"], "42259.74", "saude", "ESF Vila Santos Reis", MOBILIARIO, 374),
]


class Command(BaseCommand):
    help = "Carrega os vereadores e as emendas impositivas de 2026 (LOA 2027) com os PDFs."

    def add_arguments(self, parser):
        parser.add_argument("--com-usuarios-demo", action="store_true", help="Cria os usuários de demonstração.")
        parser.add_argument("--sem-pdf", action="store_true", help="Não anexa os arquivos PDF.")

    def handle(self, *args, **opcoes):
        for nome in VEREADORES:
            Vereador.objects.get_or_create(nome=nome)
        criadas = 0
        for numero, autores, valor, area, beneficiario, finalidade, id_portal in EMENDAS:
            emenda, nova = Emenda.objects.get_or_create(
                exercicio=2027,
                numero=numero,
                defaults={
                    "data_apresentacao": date(2026, 10, 8),
                    "valor": Decimal(valor),
                    "area": area,
                    "beneficiario": beneficiario,
                    "finalidade": finalidade,
                    "id_portal": id_portal,
                },
            )
            emenda.autores.set(Vereador.objects.filter(nome__in=autores))
            arquivo = PASTA_PDFS / f"emenda_{numero}.pdf"
            if not opcoes["sem_pdf"] and not emenda.projeto_pdf and arquivo.exists():
                with arquivo.open("rb") as pdf:
                    emenda.projeto_pdf.save(arquivo.name, File(pdf), save=True)
            criadas += int(nova)
        self.stdout.write(self.style.SUCCESS(f"Vereadores: {len(VEREADORES)} · emendas novas: {criadas} de {len(EMENDAS)}."))

        if opcoes["com_usuarios_demo"]:
            for email, nome, perfil, senha in [
                ("admin@exemplo.com", "Administrador do Sistema", Usuario.Perfil.ADMIN, "admin1234"),
                ("servidor@exemplo.com", "Servidor Exemplo", Usuario.Perfil.SERVIDOR, "demo1234"),
            ]:
                if not Usuario.objects.filter(email=email).exists():
                    Usuario.objects.create_user(email=email, password=senha, nome=nome, perfil=perfil)
            self.stdout.write(self.style.WARNING("Usuários de demonstração criados. Não use em produção."))
