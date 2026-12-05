from django.core.validators import MaxValueValidator
from django.db import models
from django.utils import timezone


class Inspection(models.Model):
    class Status(models.TextChoices):
        NEW = "nowa", "Nowa"
        ACTIVE = "w-trakcie", "W trakcie"
        EXPIRED = "wygasla", "Link wygasł"
        COMPLETED = "wykonana", "Wykonana"

    policy = models.CharField("Numer polisy", max_length=40)
    vehicle = models.CharField("Pojazd", max_length=100)
    registration = models.CharField("Numer rejestracyjny", max_length=20)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    closed_at = models.DateTimeField(null=True, blank=True)
    photos = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(8)])
    status = models.CharField(max_length=20, choices=Status, default=Status.NEW)
    token_hash = models.CharField(max_length=64, unique=True, null=True, editable=False)
    link_seed = models.CharField(max_length=43, null=True, editable=False)
    accepted_at = models.DateTimeField(null=True, blank=True)
    terms_version = models.CharField(max_length=24, blank=True)

    class Meta:
        ordering = ("-created_at", "-pk")

    @classmethod
    def with_current_status(cls, now):
        return cls.objects.annotate(
            current_status=models.Case(
                models.When(
                    status__in=[cls.Status.NEW, cls.Status.ACTIVE],
                    expires_at__lte=now,
                    then=models.Value(cls.Status.EXPIRED),
                ),
                default=models.F("status"),
                output_field=models.CharField(),
            ),
            end_at=models.functions.Coalesce("closed_at", "expires_at"),
        )

    @property
    def status_label(self):
        return self.Status(self.current_status).label


class InspectionPhoto(models.Model):
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name="shot_photos")
    slot = models.PositiveSmallIntegerField()
    image = models.BinaryField(null=True)
    storage_key = models.CharField(max_length=120, null=True, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("inspection", "slot"), name="unique_inspection_photo_slot"),
            models.CheckConstraint(condition=models.Q(slot__lt=8), name="valid_inspection_photo_slot"),
            models.CheckConstraint(
                condition=(models.Q(image__isnull=False, storage_key__isnull=True)
                           | models.Q(image__isnull=True, storage_key__isnull=False)),
                name="inspection_photo_single_source",
            ),
        ]


class PhotoOperation(models.Model):
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE)
    operation_id = models.UUIDField()
    slot = models.PositiveSmallIntegerField()
    image_digest = models.CharField(max_length=64)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("inspection", "operation_id"), name="unique_inspection_photo_operation"),
        ]
