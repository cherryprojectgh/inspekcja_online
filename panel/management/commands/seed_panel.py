from datetime import timedelta
from secrets import token_urlsafe

from django.core.management.base import BaseCommand
from django.utils import timezone

from panel.links import inspection_token, token_digest
from panel.models import Inspection


class Command(BaseCommand):
    help = "Przygotowuje przykładowe inspekcje do lokalnego panelu pracownika."

    def handle(self, *args, **options):
        now = timezone.now()
        status = Inspection.Status
        rows = [
            ("01", "Srebrny sedan", 0, 0, status.NEW),
            ("02", "Fioletowy hatchback", 1, 3, status.ACTIVE),
            ("03", "Grafitowe kombi", 2, 8, status.COMPLETED),
            ("04", "Białe coupé", 3, 8, status.COMPLETED),
            ("05", "Niebieski crossover", 9, 0, status.NEW),
            ("06", "Zielony van", 12, 0, status.NEW),
            ("07", "Czarny SUV", 15, 8, status.COMPLETED),
            ("08", "Kremowy hatchback", 18, 1, status.ACTIVE),
        ]
        for number, vehicle, days_ago, photos, current_status in rows:
            created = now - timedelta(days=days_ago)
            completed = current_status == status.COMPLETED
            registration = f"TEST {number}"
            inspection, _ = Inspection.objects.get_or_create(policy=f"DEMO-{number}", defaults={
                "vehicle": vehicle,
                "registration": registration,
                "created_at": created,
                "expires_at": created + timedelta(days=5),
                "closed_at": created + timedelta(hours=3) if completed else None,
                "photos": photos,
                "status": current_status,
            })
            if number == "01":
                seed = token_urlsafe(32)
                Inspection.objects.filter(
                    pk=inspection.pk,
                    vehicle=vehicle,
                    registration=registration,
                    status=status.NEW,
                    photos=0,
                    expires_at__gt=now,
                    token_hash__isnull=True,
                ).update(link_seed=seed, token_hash=token_digest(inspection_token(seed)))
        self.stdout.write(self.style.SUCCESS("Przykładowe inspekcje są gotowe."))
