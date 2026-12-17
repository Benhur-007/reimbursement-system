from django import forms
from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, connection, transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.delivery import private_view
from ledger.models import Role

from .access import active_grants, change_role
from .models import User
from .portal import portal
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
            return render(
                request,
                "error.html",
                {
                    "heading": "Too many attempts",
                    "guidance": "Wait five minutes before signing in again.",
                },
                status=429,
            )
        if not form.is_valid():
            return self.form_invalid(form)
        response = self.form_valid(form)
        login_throttle.succeeded(reservation)
        return response


class GrantForm(forms.Form):
    account = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by("username"),
        empty_label="Choose an account",
    )
    role = forms.ChoiceField(choices=[("", "Choose a role"), *Role.choices])
    expires_at = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
        help_text="Use Vancouver time. Leave blank for ongoing access.",
    )
    reason = forms.CharField(max_length=240)

    def clean_expires_at(self):
        expiry = self.cleaned_data["expires_at"]
        if expiry and expiry <= timezone.now():
            raise forms.ValidationError("Choose a future date and time.")
        return expiry


class RevokeForm(forms.Form):
    revoke_id = forms.IntegerField(min_value=1, max_value=2**63 - 1, widget=forms.HiddenInput)
    reason = forms.CharField(max_length=240)


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def manage_roles(request):
    if Role.ADMIN not in request.delivery.allowed_roles:
        raise PermissionDenied
    revoking = request.method == "POST" and "revoke_id" in request.POST
    granting = request.method == "POST" and not revoking
    grant_form = GrantForm(request.POST if granting else None)
    grant_form.fields["account"].queryset = grant_form.fields["account"].queryset.exclude(
        pk=request.user.pk
    )
    problem = None
    status = 200
    if request.method == "POST":
        form = RevokeForm(request.POST) if revoking else grant_form
        if form.is_valid():
            try:
                with transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(362, 2)")
                    request.delivery.check_write()
                    change_role(request.user, **form.cleaned_data)
            except DatabaseError:
                return render(
                    request,
                    "error.html",
                    {
                        "heading": "Could not confirm the change",
                        "guidance": "Check active grants before trying again.",
                    },
                    status=503,
                )
            except PermissionDenied:
                # Only a starting administrator reaches this form. The private
                # view revalidates access before releasing even an error page.
                problem = (
                    "Access unchanged. Check that the role is active and another permanent "
                    "administrator will remain."
                    if revoking
                    else "Access unchanged. Check whether this person already has the role or the expiry date has passed."
                )
                status = 403
            else:
                messages.success(request, "Role revoked." if revoking else "Role granted.")
                return redirect("account")
        else:
            status = 400
            if revoking:
                problem = "Check the selected grant and enter a reason of 1 to 240 characters."
    return portal(
        request,
        "roles.html",
        "Manage roles",
        status=status,
        form=grant_form,
        problem=problem,
        grants=active_grants().select_related("account").order_by("account__username", "role"),
        accounts=User.objects.filter(is_active=True)
        .order_by("username")
        .only("username", "first_name", "last_name"),
    )
