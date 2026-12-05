from datetime import timedelta
from secrets import token_urlsafe

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.core import signing

from .links import inspection_token, token_digest
from .models import Inspection


class OperatorForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Sprawdź nazwę użytkownika i hasło konta pracownika.",
        "inactive": "Sprawdź nazwę użytkownika i hasło konta pracownika.",
    }

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise forms.ValidationError(self.error_messages["invalid_login"], code="invalid_login")


class InspectionForm(forms.ModelForm):
    creation_request = forms.CharField(widget=forms.HiddenInput, max_length=200)
    duration = forms.TypedChoiceField(
        label="Ważność",
        choices=[(5, "5 dni"), (7, "7 dni"), (14, "14 dni")],
        coerce=int,
        initial=5,
    )

    class Meta:
        model = Inspection
        fields = ("policy", "vehicle", "registration", "duration", "creation_request")
        widgets = {
            "policy": forms.TextInput(attrs={"placeholder": "Wpisz numer polisy"}),
            "vehicle": forms.TextInput(attrs={"placeholder": "np. marka i model"}),
            "registration": forms.TextInput(attrs={"placeholder": "Wpisz numer rejestracyjny"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.initial["creation_request"] = signing.dumps(token_urlsafe(32), salt="inspection-create")

    def clean_policy(self):
        return self.cleaned_data["policy"].upper()

    def clean_registration(self):
        return self.cleaned_data["registration"].upper()

    def clean_creation_request(self):
        try:
            return signing.loads(self.cleaned_data["creation_request"], salt="inspection-create", max_age=86400)
        except signing.BadSignature:
            raise forms.ValidationError("Formularz wygasł lub jest nieprawidłowy. Otwórz ponownie panel.") from None

    def save(self, commit=True):
        self.instance.expires_at = self.instance.created_at + timedelta(days=self.cleaned_data["duration"])
        return super().save(commit)

    def create_with_link(self):
        # The signed random seed makes a retry produce the same bearer token.
        seed = self.cleaned_data["creation_request"]
        token = inspection_token(seed)
        candidate = self.save(commit=False)
        details = {field: getattr(candidate, field) for field in ("policy", "vehicle", "registration")}
        inspection, created = Inspection.objects.get_or_create(
            token_hash=token_digest(token),
            defaults={
                **details, "created_at": candidate.created_at, "expires_at": candidate.expires_at,
                "link_seed": seed,
            },
        )
        if not created and (
            any(getattr(inspection, field) != value for field, value in details.items())
            or inspection.expires_at - inspection.created_at != candidate.expires_at - candidate.created_at
        ):
            self.add_error(None, "Ten formularz został już użyty. Otwórz panel, aby dodać kolejną inspekcję.")
            return None
        if not created and inspection.link_seed is None:
            Inspection.objects.filter(pk=inspection.pk, link_seed__isnull=True).update(link_seed=seed)
        return inspection, token
