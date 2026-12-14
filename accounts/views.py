from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.contrib.auth.models import Group
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, ListView, UpdateView

from . import roles
from .forms import (RolePrivilegesForm, ThrottledAuthenticationForm,
                    UserCreateForm, UserUpdateForm)
from .models import User


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


class LoginView(auth_views.LoginView):
    template_name = "registration/login.html"
    authentication_form = ThrottledAuthenticationForm
    redirect_authenticated_user = True


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("monitoring:dashboard")

    def form_valid(self, form):
        messages.success(self.request, "Your password was changed.")
        return super().form_valid(form)


# ── User & role administration (privilege: accounts.manage_users / manage_roles)

class UserListView(PermissionRequiredMixin, ListView):
    permission_required = "accounts.manage_users"
    model = User
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    extra_context = {"nav": "users"}
    queryset = User.objects.order_by("username")


class UserCreateView(PermissionRequiredMixin, CreateView):
    permission_required = "accounts.manage_users"
    form_class = UserCreateForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user_list")
    extra_context = {"nav": "users"}

    def form_valid(self, form):
        messages.success(self.request, f"User “{form.instance.username}” created.")
        return super().form_valid(form)


class UserUpdateView(PermissionRequiredMixin, UpdateView):
    permission_required = "accounts.manage_users"
    model = User
    form_class = UserUpdateForm
    template_name = "accounts/user_form.html"
    success_url = reverse_lazy("accounts:user_list")
    extra_context = {"nav": "users"}

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["acting_user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, f"User “{form.instance.username}” updated.")
        return super().form_valid(form)


class RolesView(PermissionRequiredMixin, View):
    permission_required = "accounts.manage_roles"
    template_name = "accounts/roles.html"

    def _context(self, bound_role=None, data=None):
        rows = []
        for role in roles.EDITABLE_ROLES:
            if role == bound_role:
                form = RolePrivilegesForm(data, prefix=role)
            else:
                group = Group.objects.get(name=roles.GROUP_NAMES[role])
                form = RolePrivilegesForm(
                    prefix=role,
                    initial={"permissions": list(group.permissions.values_list("pk", flat=True))},
                )
            rows.append((role, roles.ROLE_LABELS[role], form))
        return {"nav": "roles", "rows": rows, "admin_privileges": [label for _, _, label in roles.PRIVILEGES]}

    def get(self, request):
        return render(request, self.template_name, self._context())

    def post(self, request):
        role = request.POST.get("role")
        if role not in roles.EDITABLE_ROLES:      # whitelist – never used as a raw lookup
            messages.error(request, "Unknown role.")
            return redirect("accounts:roles")
        form = RolePrivilegesForm(request.POST, prefix=role)
        if form.is_valid():
            form.save(role)
            messages.success(request, f"Privileges for {roles.ROLE_LABELS[role]} updated.")
            return redirect("accounts:roles")
        return render(request, self.template_name, self._context(role, request.POST))


@login_required
@require_POST
def toggle_active(request, pk):
    if not request.user.has_perm("accounts.manage_users"):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    user = get_object_or_404(User, pk=pk)
    if user.pk == request.user.pk:
        messages.error(request, "You cannot deactivate your own account.")
    else:
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        state = "activated" if user.is_active else "deactivated"
        messages.success(request, f"User “{user.username}” {state}.")
    return redirect("accounts:user_list")
