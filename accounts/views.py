from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from ledger.models import Role

from .access import active_grants, change_role, roles
from .models import User
from .throttle import LoginThrottle

login_throttle = LoginThrottle()


class SignIn(LoginView):
    template_name = "login.html"

    def post(self, request, *args, **kwargs):
        form = self.get_form()
        # Apply the actual authentication field's stripping, length guard and NFKC.
        name = form.fields["username"].to_python(form.data.get("username", ""))
        reservation = login_throttle.reserve(name, request.META.get("REMOTE_ADDR", "unknown"))
        if reservation is None:
            return HttpResponse("Too many attempts. Try again later.", status=429)
        if not form.is_valid():
            return self.form_invalid(form)
        response = self.form_valid(form)
        login_throttle.succeeded(reservation)
        return response


class GrantForm(forms.Form):
    account = forms.ModelChoiceField(queryset=User.objects.filter(is_active=True))
    role = forms.ChoiceField(choices=Role.choices)
    expires_at = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        help_text="Optional, Vancouver time.",
    )
    reason = forms.CharField(max_length=240)


class RevokeForm(forms.Form):
    revoke_id = forms.IntegerField(min_value=1, max_value=2**63 - 1, widget=forms.HiddenInput)
    reason = forms.CharField(max_length=240)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def manage_roles(request):
    if Role.ADMIN not in roles(request.user):
        raise PermissionDenied
    grant_form = GrantForm()
    if request.method == "POST":
        if "revoke_id" in request.POST:
            form = RevokeForm(request.POST)
            if not form.is_valid():
                return HttpResponse("Invalid revocation.", status=400)
        else:
            form = grant_form = GrantForm(request.POST)
        if form.is_valid():
            change_role(request.user, **form.cleaned_data)
            return redirect("account")
    return render(
        request,
        "roles.html",
        {"form": grant_form, "grants": active_grants().select_related("account")},
    )


@never_cache
@login_required
def account(request):
    return render(request, "account.html", {"administrator": Role.ADMIN in roles(request.user)})
