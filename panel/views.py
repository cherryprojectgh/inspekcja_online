from collections import Counter
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.views import LoginView
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import InspectionForm, OperatorForm
from .links import inspection_token, token_digest
from .models import Inspection, InspectionPhoto
from .participant import SHOTS
from .photo_storage import PhotoStorageError, read_photo, remove_photos


MAX_ROWS = 50
PERIODS = {"day": "Dzień", "week": "Tydzień", "month": "Miesiąc"}
DAY_LABELS = ("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd")
staff_required = user_passes_test(lambda user: user.is_active and user.is_staff)


class OperatorLogin(LoginView):
    template_name = "panel/login.html"
    authentication_form = OperatorForm


def participant_url(request, token):
    return request.build_absolute_uri(f"{reverse('participant_inspection')}#{token}")


def month_end(day):
    next_month = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
    return next_month - timedelta(days=1)


def date_filters(today):
    start_of_week = today - timedelta(days=today.weekday())
    return {
        "": ("Dowolny termin", None, None),
        "today": ("Dzisiaj", today, today),
        "yesterday": ("Wczoraj", today - timedelta(days=1), today - timedelta(days=1)),
        "week": ("W tym tygodniu", start_of_week, start_of_week + timedelta(days=6)),
        "month": ("W tym miesiącu", today.replace(day=1), month_end(today)),
    }


def statistics(inspections, today, period):
    if period == "day":
        start = end = today
        labels = ("00–06", "06–12", "12–18", "18–24")
    elif period == "week":
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        labels = DAY_LABELS
    else:
        start = today.replace(day=1)
        end = month_end(today)
        labels = tuple(f"{day:02d}–{min(day + 6, end.day):02d}" for day in range(1, end.day + 1, 7))

    statuses = Counter()
    buckets = [0] * len(labels)
    today_count = 0
    rows = inspections.filter(created_at__date__range=(start, end)).values_list(
        "created_at", "current_status"
    )
    for created_at, status in rows:
        created = timezone.localtime(created_at)
        statuses[status] += 1
        today_count += created.date() == today
        day_index = (created.date() - start).days
        index = created.hour // 6 if period == "day" else day_index
        if period == "month":
            index //= 7
        buckets[index] += 1

    total = statuses.total()
    peak = max(buckets)
    return {
        "start": start,
        "end": end,
        "metrics": [
            ("Łącznie", total),
            ("Dzisiaj", today_count),
            ("W trakcie", statuses[Inspection.Status.ACTIVE]),
            ("Zakończone", statuses[Inspection.Status.COMPLETED]),
        ],
        "peak": peak,
        "bars": [(label, count, count * 100 // (peak or 1)) for label, count in zip(labels, buckets)],
        "statuses": [
            (value, label, statuses[value], statuses[value] * 100 / (total or 1))
            for value, label in Inspection.Status.choices
        ],
    }


@staff_required
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def dashboard(request):
    form = InspectionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        result = form.create_with_link()
        if result:
            inspection, token = result
            response = render(request, "panel/created.html", {
                "inspection": inspection, "inspection_url": participant_url(request, token),
            })
            response.headers["Referrer-Policy"] = "no-referrer"
            return response

    when = timezone.now()
    today = timezone.localdate(when)
    dates = date_filters(today)
    filters = request.GET
    query = filters.get("q", "").strip()[:100]
    status = filters.get("status", "")
    if status not in Inspection.Status.values:
        status = ""
    basis = "closed" if filters.get("basis") == "closed" else "created"
    date_key = filters.get("date", "")
    if date_key not in dates:
        date_key = ""
    period = filters.get("period", "week")
    if period not in PERIODS:
        period = "week"

    inspections = Inspection.with_current_status(when)
    filtered = inspections
    if query:
        filtered = filtered.filter(Q(policy__icontains=query) | Q(registration__icontains=query))
    if status:
        filtered = filtered.filter(current_status=status)
    if date_key:
        field = "end_at" if basis == "closed" else "created_at"
        _, start, end = dates[date_key]
        filtered = filtered.filter(**{f"{field}__date__range": (start, end)})

    rows = list(filtered[:MAX_ROWS])
    context = {
        "form": form, "inspections": rows, "max_rows": MAX_ROWS,
        "q": query, "status": status, "basis": basis, "date": date_key, "period": period,
        "status_options": [("", "Wszystkie"), *Inspection.Status.choices],
        "date_options": [(key, value[0]) for key, value in dates.items()],
        "period_options": PERIODS.items(),
        "stats": statistics(inspections, today, period),
    }
    return render(request, "panel/dashboard.html", context)


@staff_required
@never_cache
@require_http_methods(["GET", "HEAD"])
def inspection_detail(request, pk):
    now = timezone.now()
    inspection = get_object_or_404(Inspection.with_current_status(now), pk=pk)
    link_expired = inspection.expires_at <= now or inspection.current_status == Inspection.Status.EXPIRED
    inspection_url = None
    if inspection.link_seed and not link_expired:
        token = inspection_token(inspection.link_seed)
        if token_digest(token) == inspection.token_hash:
            inspection_url = participant_url(request, token)

    slots = inspection.shot_photos.order_by("slot").values_list("slot", flat=True)
    photos = [(slot, SHOTS[slot][0]) for slot in slots]
    response = render(request, "panel/detail.html", {
        "inspection": inspection, "photos": photos, "inspection_url": inspection_url,
        "link_expired": link_expired,
    })
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@staff_required
@never_cache
@require_http_methods(["GET", "HEAD"])
def inspection_photo(request, pk, slot):
    photo = get_object_or_404(InspectionPhoto.objects.only("image", "storage_key"), inspection_id=pk, slot=slot)
    try:
        image = read_photo(photo)
    except PhotoStorageError:
        return HttpResponse("Zdjęcie chwilowo niedostępne. Spróbuj ponownie.", status=503)
    return HttpResponse(image, content_type="image/jpeg", headers={
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
    })


@staff_required
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def inspection_delete(request, pk):
    if request.method == "POST":
        try:
            with transaction.atomic():
                inspection = get_object_or_404(Inspection.objects.select_for_update(), pk=pk)
                keys = list(inspection.shot_photos.exclude(storage_key=None).values_list("storage_key", flat=True))
                inspection.delete()
                if keys:
                    transaction.on_commit(lambda: remove_photos(keys))
        except DatabaseError:
            messages.error(request, "Nie udało się usunąć inspekcji. Spróbuj ponownie.")
            return redirect("inspection_delete", pk=pk)
        messages.success(request, "Inspekcja została usunięta.")
        return redirect("dashboard")

    inspection = get_object_or_404(Inspection, pk=pk)
    return render(request, "panel/confirm_delete.html", {"inspection": inspection})
