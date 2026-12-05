from django.urls import path

from . import views

app_name = "emendas"

urlpatterns = [
    path("", views.painel, name="painel"),
    path("emenda/<int:pk>/", views.detalhe, name="detalhe"),
    path("emendas.csv", views.exportar_csv, name="exportar_csv"),
    path("entrar/", views.entrar, name="entrar"),
    path("sair/", views.sair, name="sair"),
    path("servidor/", views.menu, name="menu"),
    path("servidor/minha-senha/", views.trocar_senha, name="trocar_senha"),
    path("servidor/emendas/", views.lista, name="lista"),
    path("servidor/emendas/nova/", views.cadastrar, name="cadastrar"),
    path("servidor/emendas/<int:pk>/atualizar/", views.atualizar, name="atualizar"),
    path("servidor/emendas/<int:pk>/pdf/", views.anexar_pdf, name="anexar_pdf"),
    path("servidor/emendas/<int:pk>/lei/", views.anexar_lei, name="anexar_lei"),
    path("servidor/emendas/<int:pk>/sugestao/", views.decidir_sugestao, name="decidir_sugestao"),
    path("servidor/usuarios/", views.usuarios, name="usuarios"),
    path("servidor/usuarios/<int:pk>/ativo/", views.alternar_ativo, name="alternar_ativo"),
    path("servidor/usuarios/<int:pk>/senha/", views.redefinir_senha, name="redefinir_senha"),
]
