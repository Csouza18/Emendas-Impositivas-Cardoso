from django.shortcuts import redirect
from django.urls import reverse


class TrocaSenhaObrigatoriaMiddleware:
    """Quem entrou com senha provisória só acessa a tela de troca de senha (ou sai)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        if usuario is not None and usuario.is_authenticated and getattr(usuario, "trocar_senha", False):
            liberadas = {reverse("emendas:trocar_senha"), reverse("emendas:sair")}
            if request.path not in liberadas and not request.path.startswith("/static/"):
                return redirect("emendas:trocar_senha")
        return self.get_response(request)
