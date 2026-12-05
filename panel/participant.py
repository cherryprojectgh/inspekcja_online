from functools import wraps
from hashlib import sha256
from io import BytesIO
from uuid import UUID

from django.db import DatabaseError, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_safe
from django.views.decorators.vary import vary_on_headers
from PIL import Image

from .links import authorization_digest
from .models import Inspection, InspectionPhoto, PhotoOperation
from .photo_storage import MAX_PHOTO_BYTES, PhotoStorageError, read_photo, remove_photos, stage_photo


TERMS_VERSION = "test-1"
MAX_PHOTO_EDGE = 2048
SHOTS = (
    ("Przód pojazdu", "Stań przed samochodem. Obejmij cały przód, w tym reflektory, zderzak, szybę i tablicę.", "Ustaw telefon poziomo i zostaw trochę miejsca wokół auta.", "car-front.webp"),
    ("Tył pojazdu", "Stań za samochodem. Pokaż cały tył, w tym lampy, zderzak, szybę i tablicę.", "Sprawdź, czy kadr obejmuje cały samochód.", "car-rear.webp"),
    ("Lewy bok pojazdu", "Sfotografuj bok od strony kierowcy. Pokaż cały samochód i oba koła.", "Lewą stronę określ z miejsca kierowcy.", "car-side.webp"),
    ("Prawy bok pojazdu", "Sfotografuj bok od strony pasażera. Pokaż cały samochód i oba koła.", "Stań prostopadle do boku samochodu.", "car-side.webp"),
    ("Licznik", "Pokaż zestaw wskaźników z czytelnym całkowitym przebiegiem pojazdu.", "Na postoju włącz zapłon, jeśli ekran jest wygaszony. Unikaj odblasków.", "instruments.webp"),
    ("Numer VIN", "Poszukaj numeru VIN przy dolnej krawędzi przedniej szyby lub na słupku drzwi. Zrób zbliżenie całego numeru.", "Użyj oznaczonego rekwizytu. Cały numer powinien być ostry i bez odblasków.", "vin.jpg"),
    ("Dowód — pierwsza strona", "Ułóż pierwszą stronę testowego dowodu na płaskim podłożu. Pokaż całą stronę i jej krawędzie.", "Użyj wzoru demonstracyjnego zamiast prawdziwego dokumentu.", "document-front.svg"),
    ("Dowód — druga strona", "Odwróć testowy dowód i sfotografuj całą drugą stronę.", "Zadbaj o równomierne światło. Unikaj cieni i odbić.", "document-back.svg"),
)


class InspectionError(Exception):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def inspection_api(*methods):
    def decorate(view):
        @never_cache
        @vary_on_headers("Authorization")
        @require_http_methods(methods)
        @wraps(view)
        def response_for(request, *args, **kwargs):
            try:
                response = view(request, *args, **kwargs)
            except InspectionError as error:
                response = JsonResponse({"error": str(error)}, status=error.status)
            except (DatabaseError, PhotoStorageError):
                response = JsonResponse({"error": "Operacja chwilowo niedostępna. Spróbuj ponownie."}, status=503)
            response.headers["Referrer-Policy"] = "no-referrer"
            return response

        return response_for

    return decorate


def authorized_inspection(request, *, lock=False):
    digest = authorization_digest(request.headers.get("Authorization", ""))
    if digest:
        rows = Inspection.objects.filter(token_hash=digest)
        inspection = (rows.select_for_update() if lock else rows).first()
        if (inspection and inspection.status != Inspection.Status.EXPIRED
                and inspection.expires_at > timezone.now()):
            return inspection
    raise InspectionError("Link do inspekcji jest niedostępny.", 404)


def require_open_inspection(inspection):
    if not inspection.accepted_at:
        raise InspectionError("Najpierw zaakceptuj regulamin testowy.", 409)
    if inspection.status == Inspection.Status.COMPLETED:
        raise InspectionError("Inspekcja została już zakończona.", 409)


def inspection_state(inspection):
    completed = inspection.status == Inspection.Status.COMPLETED
    accepted = inspection.accepted_at is not None
    return JsonResponse({
        "vehicle": inspection.vehicle,
        "registration": inspection.registration,
        "expires_at": inspection.expires_at.isoformat(timespec="milliseconds"),
        "terms_version": TERMS_VERSION,
        "accepted": accepted,
        "completed": completed,
        "slots": list(inspection.shot_photos.order_by("slot").values_list("slot", flat=True)) if accepted and not completed else [],
    })


@never_cache
@require_safe
def page(request):
    shots = [
        {"title": title, "tip": tip, "hint": hint, "example": example,
         "url": reverse("participant_photo", args=[slot])}
        for slot, (title, tip, hint, example) in enumerate(SHOTS)
    ]
    response = render(request, "panel/participant.html", {"shots": shots, "terms_version": TERMS_VERSION})
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@inspection_api("GET", "HEAD")
def data(request):
    return inspection_state(authorized_inspection(request))


@csrf_exempt
@inspection_api("POST")
@transaction.atomic
def accept(request):
    inspection = authorized_inspection(request, lock=True)
    if request.headers.get("X-Inspection-Terms") != TERMS_VERSION:
        raise InspectionError("Odśwież stronę i przeczytaj aktualny regulamin.", 409)
    if not inspection.accepted_at and inspection.status != Inspection.Status.COMPLETED:
        inspection.accepted_at = timezone.now()
        inspection.terms_version = TERMS_VERSION
        inspection.status = Inspection.Status.ACTIVE
        inspection.save(update_fields=("accepted_at", "terms_version", "status"))
    return inspection_state(inspection)


def jpeg_payload(request):
    if request.content_type != "image/jpeg":
        raise InspectionError("Zdjęcie musi być w formacie JPEG.", 415)
    try:
        content = request.read(MAX_PHOTO_BYTES + 1)
    except OSError:
        raise InspectionError("Nie udało się przesłać zdjęcia. Spróbuj ponownie.", 400) from None
    if len(content) > MAX_PHOTO_BYTES:
        raise InspectionError("Zdjęcie przekracza 4 MiB. Zrób je ponownie.", 413)
    try:
        with Image.open(BytesIO(content), formats=("JPEG",)) as image:
            if max(image.size) > MAX_PHOTO_EDGE or not content.endswith(b"\xff\xd9"):
                raise ValueError
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise InspectionError("Zdjęcie jest nieczytelne lub za duże. Zrób je ponownie.", 422) from None
    return content


@csrf_exempt
@inspection_api("GET", "HEAD", "POST")
def photo(request, slot):
    inspection = authorized_inspection(request)
    require_open_inspection(inspection)
    if not 0 <= slot < len(SHOTS):
        raise InspectionError("Ujęcie jest niedostępne.", 404)
    if request.method in ("GET", "HEAD"):
        saved_photo = inspection.shot_photos.only("image", "storage_key").filter(slot=slot).first()
        if saved_photo is None:
            raise InspectionError("Ujęcie jest niedostępne.", 404)
        return HttpResponse(read_photo(saved_photo), content_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})

    try:
        operation_id = UUID(request.headers.get("X-Inspection-Operation", ""))
    except ValueError:
        raise InspectionError("Brakuje ważnego identyfikatora zapisu.", 400) from None
    content = jpeg_payload(request)
    digest = sha256(content).hexdigest()
    operations = PhotoOperation.objects.filter(inspection=inspection, operation_id=operation_id)
    staged = None if operations.exists() else stage_photo(inspection.pk, content)
    with transaction.atomic():
        inspection = authorized_inspection(request, lock=True)
        require_open_inspection(inspection)
        prior = operations.first()
        if prior:
            if staged and staged["storage_key"]:
                key = staged["storage_key"]
                transaction.on_commit(lambda: remove_photos([key]))
            if prior.slot != slot or prior.image_digest != digest:
                raise InspectionError("Ten identyfikator dotyczy innego zdjęcia.", 409)
            return inspection_state(inspection)

        old_key = inspection.shot_photos.filter(slot=slot).values_list("storage_key", flat=True).first()
        InspectionPhoto.objects.update_or_create(inspection=inspection, slot=slot, defaults=staged)
        PhotoOperation.objects.create(inspection=inspection, operation_id=operation_id, slot=slot, image_digest=digest)
        inspection.photos = inspection.shot_photos.count()
        inspection.save(update_fields=("photos",))
        if old_key:
            transaction.on_commit(lambda: remove_photos([old_key]))
        return inspection_state(inspection)


@csrf_exempt
@inspection_api("POST")
@transaction.atomic
def finish(request):
    inspection = authorized_inspection(request, lock=True)
    if inspection.status == Inspection.Status.COMPLETED:
        return inspection_state(inspection)
    require_open_inspection(inspection)
    if inspection.shot_photos.count() != len(SHOTS):
        raise InspectionError("Zapisz komplet ośmiu zdjęć przed zakończeniem inspekcji.", 409)
    inspection.status = Inspection.Status.COMPLETED
    inspection.closed_at = timezone.now()
    inspection.save(update_fields=("status", "closed_at"))
    return inspection_state(inspection)
