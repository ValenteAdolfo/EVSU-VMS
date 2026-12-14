from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from . import roles, throttle
from .models import User


class ThrottledAuthenticationForm(AuthenticationForm):
    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Invalid username or password.",
        "locked": "Too many failed attempts. Try again in a few minutes.",
    }

    def clean(self):
        username = self.cleaned_data.get("username")
        ip = self.request.META.get("REMOTE_ADDR", "") if self.request else ""
        if username and throttle.is_locked(username, ip):
            raise ValidationError(self.error_messages["locked"], code="locked")
        try:
            cleaned = super().clean()
        except ValidationError:
            if username:
                throttle.register_failure(username, ip)
            raise
        if username:
            throttle.reset(username, ip)
        return cleaned


class _PasswordMixin:
    """Shared password1/password2 validation."""

    def _validate_new_password(self, p1_name, p2_name):
        p1 = self.cleaned_data.get(p1_name)
        p2 = self.cleaned_data.get(p2_name)
        if p1 or p2:
            if p1 != p2:
                self.add_error(p2_name, "The two password fields didn't match.")
            elif p1:
                try:
                    validate_password(p1, self.instance)
                except ValidationError as exc:
                    self.add_error(p2_name, exc)


class UserCreateForm(_PasswordMixin, forms.ModelForm):
    password1 = forms.CharField(label="Password", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Confirm password", strip=False,
                                widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = User
        fields = ["username", "email", "role", "is_active"]

    def _post_clean(self):
        super()._post_clean()
        self._validate_new_password("password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])   # hashed with Argon2id
        if commit:
            user.save()
        return user


class UserUpdateForm(_PasswordMixin, forms.ModelForm):
    new_password1 = forms.CharField(label="New password (optional)", required=False, strip=False,
                                    widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    new_password2 = forms.CharField(label="Confirm new password", required=False, strip=False,
                                    widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = User
        fields = ["email", "role", "is_active"]

    def __init__(self, *args, acting_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Nobody can demote or deactivate their own account (avoids lock-out).
        if acting_user is not None and acting_user.pk == self.instance.pk:
            self.fields["role"].disabled = True
            self.fields["is_active"].disabled = True

    def _post_clean(self):
        super()._post_clean()
        self._validate_new_password("new_password1", "new_password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("new_password1"):
            user.set_password(self.cleaned_data["new_password1"])
        if commit:
            user.save()
        return user


class RolePrivilegesForm(forms.Form):
    """Checkbox list of the privileges a role holds. Only the privileges listed
    in roles.PRIVILEGES are offered (and accepted), nothing else."""

    permissions = forms.ModelMultipleChoiceField(
        queryset=None, required=False, widget=forms.CheckboxSelectMultiple)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["permissions"].queryset = roles.privilege_queryset()
        labels = {(a, c): label for a, c, label in roles.PRIVILEGES}
        self.fields["permissions"].label_from_instance = (
            lambda p: labels.get((p.content_type.app_label, p.codename), p.codename))

    def save(self, role):
        group = Group.objects.get(name=roles.GROUP_NAMES[role])
        group.permissions.set(self.cleaned_data["permissions"])
        return group
