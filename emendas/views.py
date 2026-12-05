import csv
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    AnexarLeiForm,
    AnexarPdfForm,
    AtualizarEmendaForm,
    EmendaForm,
    LoginForm,
    RedefinirSenhaForm,
    UsuarioCriarForm,
)
from .leitor_pdf import analisar_lei, extrair_texto
from .models import Emenda, Usuario, Vereador
from .permissoes import somente_admin

ORDENACOES = {
    "numero": ("exercicio", "numero"),
    "valor": ("-valor", "numero"),
    "data": ("-data_apresentacao", "numero"),
    "atualizado": ("-atualizado_em", "numero"),
}


# --------------------------------------------------------------------------
# Painel público (RF04) - sem login
# --------------------------------------------------------------------------
def _filtrar(request):
    filtros = {
        "vereador": request.GET.get("vereador", ""),
        "area": request.GET.get("area", ""),
        "situacao": request.GET.get("situacao", ""),
        "busca": request.GET.get("busca", "").strip(),
        "ordem": request.GET.get("ordem", "numero"),
    }
    qs = Emenda.objects.all().prefetch_related("autores")
    if filtros["vereador"].isdigit():
        qs = qs.filter(autores__id=int(filtros["vereador"]))
    if filtros["area"] in Emenda.Area.values:
        qs = qs.filter(area=filtros["area"])
    if filtros["situacao"] in Emenda.Situacao.values:
        qs = qs.filter(situacao=filtros["situacao"])
    if filtros["busca"]:
        b = filtros["busca"]
        qs = qs.filter(Q(beneficiario__icontains=b) | Q(finalidade__icontains=b) | Q(numero__icontains=b) | Q(autores__nome__icontains=b))
    if filtros["ordem"] not in ORDENACOES:
        filtros["ordem"] = "numero"
    return qs.distinct().order_by(*ORDENACOES[filtros["ordem"]]), filtros


def _barras(itens):
    maior = max([i["n"] for i in itens] + [1])
    for i in itens:
        i["largura"] = round(i["n"] / maior * 100, 1)
    return itens


def painel(request):
    emendas, filtros = _filtrar(request)
    lista_emendas = list(emendas)
    total_qtd = len(lista_emendas)
    total_valor = sum((e.valor for e in lista_emendas), Decimal("0"))
    concluido = sum((e.valor for e in lista_emendas if e.situacao == Emenda.Situacao.CONCLUIDA), Decimal("0"))

    contagem = {}
    for e in lista_emendas:
        autores = list(e.autores.all())
        for v in autores:
            item = contagem.setdefault(v.nome, {"rotulo": v.nome, "n": 0, "individuais": 0})
            item["n"] += 1
            item["individuais"] += 1 if len(autores) == 1 else 0
    por_vereador = sorted(contagem.values(), key=lambda i: (-i["n"], i["rotulo"]))
    for i in por_vereador:
        i["detalhe"] = f"{i['n']} emenda(s) · {i['individuais']} individual(is), {i['n'] - i['individuais']} coletiva(s)"

    por_area = []
    for valor, rotulo in Emenda.Area.choices:
        n = sum(1 for e in lista_emendas if e.area == valor)
        if n:
            pct = round(n / total_qtd * 100)
            por_area.append({"rotulo": rotulo, "n": n, "detalhe": f"{n} emenda(s) · {pct}% do total"})
    por_area.sort(key=lambda i: -i["n"])

    por_situacao = []
    for valor, rotulo in Emenda.Situacao.choices:
        n = sum(1 for e in lista_emendas if e.situacao == valor)
        por_situacao.append({"chave": valor, "rotulo": rotulo, "n": n, "detalhe": f"{n} emenda(s)"})

    pagina = Paginator(lista_emendas, 10).get_page(request.GET.get("pagina"))
    parametros = request.GET.copy()
    parametros.pop("pagina", None)
    contexto = {
        "pagina": pagina,
        "filtros": filtros,
        "parametros": parametros.urlencode(),
        "filtros_ativos": any(filtros[k] for k in ("vereador", "area", "situacao", "busca")),
        "total_qtd": total_qtd,
        "total_valor": total_valor,
        "pct_concluido": round(concluido / total_valor * 100) if total_valor else 0,
        "valor_concluido": concluido,
        "qtd_vereadores": len(por_vereador),
        "qtd_nao_iniciadas": por_situacao[0]["n"],
        "qtd_concluidas": sum(i["n"] for i in por_situacao if i["chave"] == Emenda.Situacao.CONCLUIDA),
        "graf_vereador": _barras(por_vereador),
        "graf_area": _barras(por_area),
        "graf_situacao": _barras(por_situacao),
        "vereadores": Vereador.objects.filter(emendas__isnull=False).distinct().order_by("nome"),
        "areas": Emenda.Area.choices,
        "situacoes": Emenda.Situacao.choices,
        "ultima_atualizacao": Emenda.objects.order_by("-atualizado_em").values_list("atualizado_em", flat=True).first(),
    }
    return render(request, "emendas/painel.html", contexto)


def detalhe(request, pk):
    emenda = get_object_or_404(Emenda.objects.prefetch_related("autores"), pk=pk)
    return render(request, "emendas/detalhe.html", {"emenda": emenda})


def exportar_csv(request):
    emendas, _ = _filtrar(request)
    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = 'attachment; filename="emendas_impositivas_cardoso.csv"'
    resposta.write("﻿")
    escritor = csv.writer(resposta, delimiter=";")
    escritor.writerow(["Exercicio", "Numero", "Data", "Autores", "Area", "Beneficiario", "Finalidade", "Valor", "Situacao"])
    for e in emendas:
        escritor.writerow([
            e.exercicio, e.numero, e.data_apresentacao.strftime("%d/%m/%Y"), e.autores_texto,
            e.get_area_display(), e.beneficiario, e.finalidade, f"{e.valor:.2f}".replace(".", ","), e.get_situacao_display(),
        ])
    return resposta


# --------------------------------------------------------------------------
# Autenticação (RF01 / RNF01)
# --------------------------------------------------------------------------
def entrar(request):
    if request.user.is_authenticated:
        return redirect("emendas:menu")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        usuario = Usuario.objects.filter(email__iexact=email).first()
        if usuario and usuario.esta_bloqueado():
            minutos = max(1, int((usuario.bloqueado_ate - timezone.now()).total_seconds() // 60) + 1)
            messages.error(request, f"Acesso bloqueado temporariamente por excesso de tentativas. Tente novamente em {minutos} minuto(s).")
        else:
            autenticado = authenticate(request, username=email, password=form.cleaned_data["senha"])
            if autenticado is None:
                if usuario:
                    usuario.tentativas_falhas += 1
                    if usuario.tentativas_falhas >= settings.LOGIN_MAX_TENTATIVAS:
                        usuario.bloqueado_ate = timezone.now() + timedelta(minutes=settings.LOGIN_BLOQUEIO_MINUTOS)
                        usuario.tentativas_falhas = 0
                    usuario.save(update_fields=["tentativas_falhas", "bloqueado_ate"])
                    if usuario.esta_bloqueado():
                        messages.error(request, f"Acesso bloqueado por {settings.LOGIN_BLOQUEIO_MINUTOS} minutos após {settings.LOGIN_MAX_TENTATIVAS} tentativas incorretas.")
                        return render(request, "emendas/login.html", {"form": LoginForm()})
                messages.error(request, "E-mail ou senha incorretos.")  # mensagem genérica
            else:
                autenticado.tentativas_falhas = 0
                autenticado.bloqueado_ate = None
                autenticado.save(update_fields=["tentativas_falhas", "bloqueado_ate"])
                login(request, autenticado)
                if autenticado.trocar_senha:
                    return redirect("emendas:trocar_senha")
                destino = request.GET.get("next", "")
                if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
                    return redirect(destino)
                return redirect("emendas:menu")
    return render(request, "emendas/login.html", {"form": form})


@require_POST
def sair(request):
    logout(request)
    messages.success(request, "Você saiu do sistema com segurança.")
    return redirect("emendas:entrar")


@login_required
def trocar_senha(request):
    obrigatoria = request.user.trocar_senha
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data["old_password"] == form.cleaned_data["new_password1"]:
            form.add_error("new_password1", "A nova senha precisa ser diferente da atual.")
        else:
            usuario = form.save()
            usuario.trocar_senha = False
            usuario.save(update_fields=["trocar_senha"])
            update_session_auth_hash(request, usuario)
            messages.success(request, "Sua senha foi alterada com sucesso." + (" Agora você já pode usar o sistema." if obrigatoria else ""))
            return redirect("emendas:menu")
    return render(request, "emendas/trocar_senha.html", {"form": form, "obrigatoria": obrigatoria})


# --------------------------------------------------------------------------
# Área interna
# --------------------------------------------------------------------------
@login_required
def menu(request):
    resumo = [
        {"chave": valor, "texto": f"{Emenda.objects.filter(situacao=valor).count()} {rotulo}"}
        for valor, rotulo in Emenda.Situacao.choices
    ]
    return render(request, "emendas/menu.html", {"resumo": resumo, "total": Emenda.objects.count()})


@login_required
def cadastrar(request):
    form = EmendaForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            emenda = form.save(commit=False)
            emenda.registrado_por = request.user
            emenda.save()
            form.save_m2m()
            messages.success(request, f"Emenda {emenda.numero} cadastrada com sucesso e já publicada no painel público.")
            return redirect("emendas:lista")
        messages.error(request, "Não foi possível salvar. Corrija os campos indicados.")
    return render(request, "emendas/cadastro.html", {"form": form})


@login_required
def lista(request):
    emendas = Emenda.objects.prefetch_related("autores").order_by("exercicio", "numero")
    return render(request, "emendas/lista.html", {"emendas": emendas, "situacoes": Emenda.Situacao.choices})


@login_required
@require_POST
def atualizar(request, pk):
    emenda = get_object_or_404(Emenda, pk=pk)
    form = AtualizarEmendaForm(request.POST)
    if not form.is_valid():
        for erros in form.errors.values():
            messages.error(request, f"Emenda {emenda.numero}: {erros[0]}")
        return redirect("emendas:lista")
    emenda.situacao = form.cleaned_data["situacao"]
    if form.cleaned_data["valor"]:
        emenda.valor = form.cleaned_data["valor"]
    if "dotacao" in request.POST:
        emenda.dotacao = form.cleaned_data["dotacao"].strip()
    if emenda.sugestao_situacao == emenda.situacao:
        emenda.sugestao_situacao, emenda.sugestao_motivo = "", ""
    emenda.registrado_por = request.user
    emenda.save()
    messages.success(request, f'Emenda {emenda.numero} atualizada para "{emenda.get_situacao_display()}".')
    return redirect("emendas:lista")


@login_required
@require_POST
def anexar_pdf(request, pk):
    emenda = get_object_or_404(Emenda, pk=pk)
    form = AnexarPdfForm(request.POST, request.FILES, instance=emenda)
    if form.is_valid():
        form.save()
        messages.success(request, f"Projeto da emenda {emenda.numero} anexado. Já está disponível no painel público.")
    else:
        messages.error(request, f"Emenda {emenda.numero}: {form.errors['projeto_pdf'][0]}")
    return redirect("emendas:lista")


@login_required
@require_POST
def anexar_lei(request, pk):
    emenda = get_object_or_404(Emenda, pk=pk)
    form = AnexarLeiForm(request.POST, request.FILES, instance=emenda)
    if form.is_valid():
        emenda = form.save(commit=False)
        numero_lei, sugestao, motivo = analisar_lei(extrair_texto(emenda.lei_pdf), emenda)
        emenda.lei_numero = numero_lei
        emenda.sugestao_situacao, emenda.sugestao_motivo = sugestao, motivo
        emenda.save()
        messages.success(request, f"Lei aprovada da emenda {emenda.numero} anexada. Já está disponível no painel público.")
        if sugestao:
            messages.info(request, f"Emenda {emenda.numero}: {motivo} Sugestão: mudar a situação para \"Aprovada\". Confirme na lista.")
        else:
            messages.info(request, f"Emenda {emenda.numero}: {motivo}")
    else:
        messages.error(request, f"Emenda {emenda.numero}: {form.errors['lei_pdf'][0]}")
    return redirect("emendas:lista")


@login_required
@require_POST
def decidir_sugestao(request, pk):
    """Aplica ou descarta a situação sugerida pela leitura automática do documento."""
    emenda = get_object_or_404(Emenda, pk=pk)
    if not emenda.sugestao_situacao:
        messages.info(request, f"Emenda {emenda.numero}: não há sugestão pendente.")
        return redirect("emendas:lista")
    if request.POST.get("acao") == "aplicar":
        emenda.situacao = emenda.sugestao_situacao
        emenda.registrado_por = request.user
        messages.success(request, f'Emenda {emenda.numero} atualizada para "{emenda.get_situacao_display()}" a partir da leitura do documento.')
    else:
        messages.info(request, f"Sugestão da emenda {emenda.numero} descartada.")
    emenda.sugestao_situacao, emenda.sugestao_motivo = "", ""
    emenda.save()
    return redirect("emendas:lista")


# --------------------------------------------------------------------------
# Usuários - somente administrador
# --------------------------------------------------------------------------
@somente_admin
def usuarios(request):
    form = UsuarioCriarForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            novo = form.save()
            messages.success(request, f"Usuário {novo.nome} cadastrado. Informe o e-mail {novo.email} e a senha provisória: no primeiro acesso, a pessoa vai criar a própria senha.")
            return redirect("emendas:usuarios")
        messages.error(request, "Não foi possível cadastrar. Corrija os campos indicados.")
    return render(request, "emendas/usuarios.html", {"form": form, "usuarios": Usuario.objects.all()})


@somente_admin
@require_POST
def alternar_ativo(request, pk):
    alvo = get_object_or_404(Usuario, pk=pk)
    if alvo == request.user:
        messages.error(request, "Você não pode desativar o próprio usuário.")
    elif alvo.is_active and alvo.eh_admin and Usuario.objects.filter(perfil=Usuario.Perfil.ADMIN, is_active=True).count() <= 1:
        messages.error(request, "É preciso manter pelo menos um administrador ativo.")
    else:
        alvo.is_active = not alvo.is_active
        alvo.save(update_fields=["is_active"])
        messages.success(request, f"Usuário {alvo.nome} {'reativado' if alvo.is_active else 'desativado'}.")
    return redirect("emendas:usuarios")


@somente_admin
@require_POST
def redefinir_senha(request, pk):
    alvo = get_object_or_404(Usuario, pk=pk)
    form = RedefinirSenhaForm(alvo, request.POST)
    if form.is_valid():
        alvo.set_password(form.cleaned_data["senha"])
        alvo.trocar_senha = True
        alvo.tentativas_falhas = 0
        alvo.bloqueado_ate = None
        alvo.save()
        messages.success(request, f"Senha provisória de {alvo.nome} redefinida. No próximo acesso, a pessoa vai criar uma senha própria.")
    else:
        messages.error(request, f"{alvo.nome}: {' '.join(form.errors['senha'])}")
    return redirect("emendas:usuarios")
