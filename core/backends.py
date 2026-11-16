from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class CorreoOUsuarioBackend(ModelBackend):
    """Accept unique email addresses and preserve existing username sign-in."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        model = get_user_model()
        identifier = username.strip()
        if "@" not in identifier:
            return super().authenticate(request, username=identifier, password=password, **kwargs)
        users = list(model._default_manager.filter(Q(username=identifier) | Q(email__iexact=identifier)).distinct()[:2])
        if len(users) != 1:
            model().set_password(password)
            return None
        user = users[0]
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
