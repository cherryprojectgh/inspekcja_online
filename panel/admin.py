from django import forms
from django.contrib.admin import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm
from django.urls import reverse_lazy

from .forms import OperatorForm


class AccountAdminLoginForm(OperatorForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_superuser:
            raise forms.ValidationError("Zaloguj się kontem administratora.", code="not_admin")


class AccountAdminSite(AdminSite):
    site_header = "Inspekcja online · Użytkownicy"
    site_title = "Inspekcja online"
    site_url = reverse_lazy("dashboard")
    login_form = AccountAdminLoginForm

    def has_permission(self, request):
        return super().has_permission(request) and request.user.is_superuser


class AccountCreationForm(AdminUserCreationForm):
    is_staff = forms.BooleanField(label="Dostęp do panelu pracownika", required=False, initial=True)


class AccountAdmin(UserAdmin):
    add_form = AccountCreationForm
    add_fieldsets = UserAdmin.add_fieldsets + (("Dostęp do aplikacji", {"fields": ("is_staff",)}),)


accounts_admin = AccountAdminSite(name="account_admin")
accounts_admin.register(get_user_model(), AccountAdmin)
