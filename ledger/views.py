import re

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.db.models import F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.access import visible_requests
from accounts.delivery import private_view
from accounts.portal import portal

from .models import AccessLog, ReceiptFile, ReceiptImage
from .storage import FORMATS, read_verified, stage


def limit_body(get_response):
    # Bound multipart input before CSRF middleware parses the request.
    def middleware(request):
        if request.method == "POST":
            upload = re.fullmatch(
                r"/(?:receipts|purchases/(?:new|[0-9]+/correct))/", request.path_info
            )
            limit = 16_000_000 if upload else 128_000
            length = request.META.get("CONTENT_LENGTH") or "0"
            if not length.isdecimal() or len(length) > 10 or int(length) > limit:
                return render(
                    request,
                    "error.html",
                    {
                        "heading": "Request too large",
                        "guidance": "Reduce the file size or shorten your entry and try again.",
                    },
                    status=413,
                )
        return get_response(request)

    return middleware


def linked_images(delivery):
    return ReceiptImage.objects.filter(
        revision__request__in=visible_requests(delivery), file__request=F("revision__request")
    )


@never_cache
@private_view
@require_http_methods(["GET", "POST"])
def receipts(request):
    error = None
    if request.method == "POST":
        try:
            if set(request.FILES) != {"images"}:
                raise ValidationError("Select receipt images.")
            stage(request.user, request.FILES.getlist("images"), delivery=request.delivery)
        except ValidationError as exc:
            error = exc.messages[0]
        except OSError, DatabaseError:
            return render(
                request,
                "error.html",
                {
                    "heading": "Storage unavailable",
                    "guidance": "Check your private receipt list before retrying.",
                },
                status=503,
            )
        else:
            messages.success(request, "Images stored privately. No request was submitted.")
            return redirect("receipts")
    return portal(
        request,
        "receipts.html",
        "Private receipts",
        error=error,
        staged=ReceiptFile.objects.filter(staged_by=request.user, request=None).order_by("id"),
        linked=linked_images(request.delivery)
        .select_related("revision")
        .order_by("revision__request_id", "revision__number", "position"),
        status=400 if error else 200,
    )


@never_cache
@private_view
@require_safe
def download(request, pk=None, image_pk=None):
    receipt = None
    filename = "receipt"
    if image_pk is not None and image_pk <= 2**63 - 1:
        image = (
            linked_images(request.delivery)
            .select_related("revision", "file")
            .filter(pk=image_pk)
            .first()
        )
        if image:
            receipt = image.file
            filename = f"R-{receipt.request_id}-revision-{image.revision.number}-image-{image.position}"
    elif pk is not None and pk <= 2**63 - 1:
        receipt = (
            ReceiptFile.objects.filter(pk=pk)
            .filter(
                Q(staged_by=request.user, request=None)
                | Q(pk__in=linked_images(request.delivery).values("file_id"))
            )
            .first()
        )
    try:
        if receipt is None:
            AccessLog.objects.create(actor=request.user, allowed=False)
            raise Http404
        try:
            data = read_verified(receipt)
        except OSError:
            AccessLog.objects.create(actor=request.user, allowed=False)
            raise Http404 from None
        AccessLog.objects.create(
            actor=request.user, allowed=True, receipt=receipt, request_id=receipt.request_id
        )
    except DatabaseError:
        return HttpResponse("Receipt unavailable.", status=503)
    response = HttpResponse(data, content_type=FORMATS[receipt.image_format][0])
    response["Content-Disposition"] = (
        f'attachment; filename="{filename}.{receipt.image_format.lower()}"'
    )
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
