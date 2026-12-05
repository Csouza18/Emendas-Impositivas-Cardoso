from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def somente_admin(view):
    """Exige login e perfil de administrador; outros perfis recebem erro 403."""

    @login_required
    @wraps(view)
    def interna(request, *args, **kwargs):
        if not request.user.eh_admin:
            raise PermissionDenied("Somente administradores podem gerenciar usuários.")
        return view(request, *args, **kwargs)

    return interna
