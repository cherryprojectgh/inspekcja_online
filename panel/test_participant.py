from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import DatabaseError, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .links import token_digest
from .models import Inspection, InspectionPhoto, PhotoOperation
from .participant import MAX_PHOTO_BYTES, SHOTS, TERMS_VERSION
from .photo_storage import PhotoStorageError


def jpeg(color="white", size=(8, 8)):
    buffer = BytesIO()
    Image.new("RGB", size, color).save(buffer, format="JPEG")
    return buffer.getvalue()


def create_case(token, registration, **fields):
    return Inspection.objects.create(
        policy="TEST " + registration, vehicle="Fikcyjny pojazd", registration=registration,
        expires_at=timezone.now() + timedelta(days=5), token_hash=token_digest(token), **fields,
    )


def authorization(token):
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


def upload(client, token, slot, data, operation_id=None):
    return client.post(
        reverse("participant_photo", args=(slot,)), data, content_type="image/jpeg",
        HTTP_X_INSPECTION_OPERATION=str(operation_id or uuid4()), **authorization(token),
    )


class ParticipantTests(TestCase):
    first_token = "a" * 64
    second_token = "b" * 64

    def setUp(self):
        self.first = create_case(self.first_token, "REKWIZYT 01")
        self.second = create_case(self.second_token, "REKWIZYT 02")
        self.browser = Client(enforce_csrf_checks=True)

    def accept(self, token, version=TERMS_VERSION):
        return self.browser.post(reverse("participant_accept"), HTTP_X_INSPECTION_TERMS=version, **authorization(token))

    def test_resume_correct_and_finish_eight_shots(self):
        data_url = reverse("participant_inspection_data")
        finish_url = reverse("participant_finish")
        photo_url = reverse("participant_photo", args=(0,))
        auth = authorization(self.first_token)
        front = jpeg()
        self.assertEqual(upload(self.browser, self.first_token, 0, front).status_code, 409)
        self.assertEqual(self.browser.post(reverse("participant_accept")).status_code, 404)
        self.assertEqual(self.accept(self.first_token, "old").status_code, 409)
        self.assertTrue(self.accept(self.first_token).json()["accepted"])
        self.first.refresh_from_db()
        accepted_at = self.first.accepted_at
        self.assertEqual(self.first.terms_version, TERMS_VERSION)
        self.assertEqual(self.first.status, Inspection.Status.ACTIVE)
        self.assertTrue(self.accept(self.first_token).json()["accepted"])
        self.first.refresh_from_db()
        self.assertEqual(self.first.accepted_at, accepted_at)

        self.assertEqual(upload(self.browser, self.first_token, 8, front).status_code, 404)
        for slot in range(3):
            saved = upload(self.browser, self.first_token, slot, front)
            self.assertEqual(saved.json()["slots"], list(range(slot + 1)))
        resumed = Client(enforce_csrf_checks=True)
        state = resumed.get(data_url, **auth).json()
        self.assertTrue(state["accepted"])
        self.assertEqual(state["slots"], [0, 1, 2])
        self.assertEqual(resumed.get(photo_url).status_code, 404)
        self.accept(self.second_token)
        self.assertEqual(resumed.get(photo_url, **authorization(self.second_token)).status_code, 404)
        other = jpeg("black")
        self.assertEqual(upload(self.browser, self.second_token, 0, other).json()["slots"], [0])
        self.assertEqual(resumed.get(photo_url, **authorization(self.second_token)).content, other)
        photo = resumed.get(photo_url, **auth)
        self.assertEqual(photo.content, front)
        self.assertIn("no-store", photo["Cache-Control"])
        self.assertEqual(photo["Referrer-Policy"], "no-referrer")

        for slot in range(3, 7):
            self.assertEqual(upload(resumed, self.first_token, slot, front).status_code, 200)
        self.assertEqual(resumed.post(finish_url, **auth).status_code, 409)
        self.assertEqual(upload(resumed, self.first_token, 7, front).json()["slots"], list(range(8)))
        self.assertEqual(upload(resumed, self.first_token, 0, jpeg("green")).json()["slots"], list(range(8)))
        self.assertTrue(resumed.post(finish_url, **auth).json()["completed"])
        self.first.refresh_from_db()
        closed_at = self.first.closed_at
        self.assertIsNotNone(closed_at)
        self.assertEqual(self.first.photos, 8)
        self.assertTrue(resumed.post(finish_url, **auth).json()["completed"])
        self.first.refresh_from_db()
        self.assertEqual(self.first.closed_at, closed_at)
        self.assertTrue(resumed.get(data_url, **auth).json()["completed"])
        self.assertEqual(resumed.get(photo_url, **auth).status_code, 409)
        self.assertEqual(upload(resumed, self.first_token, 0, front).status_code, 409)

        with patch("panel.participant.timezone.now", return_value=self.first.expires_at):
            for url in (data_url, photo_url):
                self.assertEqual(resumed.get(url, **auth).status_code, 404)
            self.assertEqual(resumed.post(finish_url, **auth).status_code, 404)
            self.assertEqual(self.accept(self.first_token).status_code, 404)
            self.assertEqual(upload(resumed, self.first_token, 0, front).status_code, 404)

    def test_validate_and_retry_failed_replacement(self):
        self.accept(self.first_token)
        auth = authorization(self.first_token)
        photo_url = reverse("participant_photo", args=(0,))
        first_id, replacement_id = uuid4(), uuid4()
        initial, replacement = jpeg(), jpeg("green")
        for invalid in (b"not a JPEG", initial[:-2], jpeg(size=(2049, 1))):
            self.assertEqual(upload(self.browser, self.first_token, 0, invalid).status_code, 422)
        self.assertEqual(upload(self.browser, self.first_token, 0, bytes(MAX_PHOTO_BYTES + 1)).status_code, 413)
        self.assertEqual(upload(self.browser, self.first_token, 0, initial, first_id).json()["slots"], [0])
        self.assertEqual(upload(self.browser, self.first_token, 0, initial, first_id).json()["slots"], [0])
        self.assertEqual(upload(self.browser, self.first_token, 1, initial, first_id).status_code, 409)
        self.assertEqual(upload(self.browser, self.first_token, 0, replacement, first_id).status_code, 409)
        with patch("panel.participant.PhotoOperation.objects.create", side_effect=DatabaseError):
            self.assertEqual(upload(self.browser, self.first_token, 0, replacement, replacement_id).status_code, 503)
        self.assertEqual(self.browser.get(photo_url, **auth).content, initial)
        self.assertEqual(upload(self.browser, self.first_token, 0, replacement, replacement_id).json()["slots"], [0])
        self.assertEqual(upload(self.browser, self.first_token, 0, initial, first_id).json()["slots"], [0])
        self.assertEqual(self.browser.get(photo_url, **auth).content, replacement)
        self.assertEqual(PhotoOperation.objects.filter(inspection=self.first).count(), 2)

    def test_expiry_is_checked_again_when_saving(self):
        self.accept(self.first_token)
        deadline = self.first.expires_at
        with patch("panel.participant.timezone.now", side_effect=[deadline - timedelta(milliseconds=1), deadline]):
            self.assertEqual(upload(self.browser, self.first_token, 0, jpeg()).status_code, 404)
        self.assertFalse(self.first.shot_photos.exists())

    @override_settings(SUPABASE_STORAGE_URL="https://storage.example.test")
    @patch("panel.photo_storage.storage_request")
    def test_private_storage_upload_retry_and_replacement(self, storage_request):
        self.accept(self.first_token)
        self.accept(self.second_token)
        photo_url = reverse("participant_photo", args=(0,))
        initial, replacement = jpeg(), jpeg("green")
        operation_id = uuid4()

        self.assertEqual(upload(self.browser, self.first_token, 0, initial, operation_id).status_code, 200)
        old_photo = self.first.shot_photos.get(slot=0)
        self.assertIsNone(old_photo.image)
        storage_request.assert_called_once_with("POST", key=old_photo.storage_key, body=initial, content_type="image/jpeg")
        storage_request.reset_mock()
        self.assertEqual(upload(self.browser, self.first_token, 0, initial, operation_id).status_code, 200)
        self.assertEqual(self.browser.get(photo_url, **authorization(self.second_token)).status_code, 404)
        storage_request.assert_not_called()

        storage_request.side_effect = PhotoStorageError
        self.assertEqual(upload(self.browser, self.first_token, 0, replacement).status_code, 503)
        self.assertEqual(self.first.shot_photos.get(slot=0).storage_key, old_photo.storage_key)

        storage_request.side_effect = None
        storage_request.reset_mock()
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(upload(self.browser, self.first_token, 0, replacement).status_code, 200)
        new_photo = self.first.shot_photos.get(slot=0)
        self.assertNotEqual(new_photo.storage_key, old_photo.storage_key)
        self.assertIn(old_photo.storage_key, storage_request.call_args.kwargs["body"].decode())
        self.assertEqual(storage_request.call_args.args, ("DELETE",))

        storage_request.return_value = replacement
        response = self.browser.get(photo_url, **authorization(self.first_token))
        self.assertEqual(response.content, replacement)
        self.assertIn("no-store", response["Cache-Control"])
        storage_request.assert_called_with("GET", key=new_photo.storage_key)

    def test_operator_gallery_shows_saved_shots_for_the_selected_case(self):
        self.first.status = Inspection.Status.COMPLETED
        self.first.closed_at = timezone.now()
        self.first.expires_at = self.first.closed_at - timedelta(seconds=1)
        self.first.save(update_fields=("status", "closed_at", "expires_at"))
        front = jpeg()
        InspectionPhoto.objects.create(inspection=self.first, slot=5, image=jpeg("green"))
        InspectionPhoto.objects.create(inspection=self.first, slot=0, image=front)
        InspectionPhoto.objects.create(inspection=self.second, slot=7, image=jpeg("black"))
        detail = reverse("inspection_detail", args=(self.first.pk,))
        front_url = reverse("inspection_photo", args=(self.first.pk, 0))
        self.assertEqual(self.browser.get(front_url, **authorization(self.second_token)).status_code, 302)

        viewer = get_user_model().objects.create_user("viewer-gallery-test")
        self.browser.force_login(viewer)
        self.assertEqual(self.browser.get(detail).status_code, 302)
        self.assertEqual(self.browser.get(front_url).status_code, 302)

        operator = get_user_model().objects.create_user("staff-gallery-test", is_staff=True)
        self.browser.force_login(operator)
        gallery = self.browser.get(detail)
        self.assertEqual(gallery.context["photos"], [(0, "Przód pojazdu"), (5, "Numer VIN")])
        self.assertContains(gallery, "Zdjęcia klienta")
        self.assertContains(gallery, "Numer VIN")
        self.assertNotContains(gallery, "Dowód — druga strona")
        image = self.browser.get(front_url)
        self.assertEqual(image["Content-Type"], "image/jpeg")
        self.assertIn("no-store", image["Cache-Control"])
        self.assertEqual(bytes(image.content), front)
        self.assertEqual(self.browser.get(reverse("inspection_photo", args=(self.second.pk, 0))).status_code, 404)

    def test_delete_requires_staff_confirmation_and_removes_only_its_case(self):
        inspection_id = self.first.pk
        delete_url = reverse("inspection_delete", args=(inspection_id,))
        detail_url = reverse("inspection_detail", args=(inspection_id,))
        client_url = reverse("participant_inspection_data")
        InspectionPhoto.objects.create(inspection=self.first, slot=0, image=jpeg())
        InspectionPhoto.objects.create(inspection=self.second, slot=0, image=jpeg("green"))
        PhotoOperation.objects.create(inspection=self.first, slot=0, operation_id=uuid4(), image_digest="0" * 64)

        client = Client()
        self.assertEqual(client.get(delete_url).status_code, 302)
        self.assertEqual(client.post(delete_url).status_code, 302)
        client.force_login(get_user_model().objects.create_user("viewer-delete-test"))
        self.assertEqual(client.post(delete_url).status_code, 302)
        self.assertTrue(Inspection.objects.filter(pk=inspection_id).exists())

        operator = get_user_model().objects.create_user("staff-delete-test", is_staff=True)
        self.browser.force_login(operator)
        confirmation = self.browser.get(delete_url)
        self.assertContains(confirmation, "Tej operacji nie można cofnąć.")
        self.assertContains(confirmation, "Anuluj")
        self.assertContains(self.browser.get(detail_url), "Usuń inspekcję")
        self.assertTrue(Inspection.objects.filter(pk=inspection_id).exists())
        self.assertEqual(self.browser.post(delete_url).status_code, 403)
        self.assertTrue(Inspection.objects.filter(pk=inspection_id).exists())

        csrf = {"HTTP_X_CSRFTOKEN": self.browser.cookies["csrftoken"].value}
        with patch("panel.views.Inspection.delete", side_effect=DatabaseError):
            retry = self.browser.post(delete_url, **csrf, follow=True)
        self.assertContains(retry, "Nie udało się usunąć inspekcji. Spróbuj ponownie.")
        self.assertTrue(InspectionPhoto.objects.filter(inspection_id=inspection_id).exists())

        deleted = self.browser.post(delete_url, **csrf, follow=True)
        self.assertContains(deleted, "Inspekcja została usunięta.")
        self.assertFalse(Inspection.objects.filter(pk=inspection_id).exists())
        self.assertFalse(InspectionPhoto.objects.filter(inspection_id=inspection_id).exists())
        self.assertFalse(PhotoOperation.objects.filter(inspection_id=inspection_id).exists())
        self.assertEqual(client.get(client_url, **authorization(self.first_token)).status_code, 404)
        self.assertEqual(client.get(client_url, **authorization(self.second_token)).status_code, 200)
        self.assertTrue(InspectionPhoto.objects.filter(inspection=self.second).exists())


class ParticipantConcurrencyTests(TransactionTestCase):
    def test_last_photo_and_finish_serialize(self):
        token = "c" * 64
        inspection = create_case(token, "REKWIZYT 03", accepted_at=timezone.now(),
                                 terms_version=TERMS_VERSION, status=Inspection.Status.ACTIVE, photos=7)
        contents = jpeg()
        InspectionPhoto.objects.bulk_create([
            InspectionPhoto(inspection=inspection, slot=slot, image=contents) for slot in range(len(SHOTS) - 1)
        ])
        operation_id = uuid4()
        barrier = Barrier(2, timeout=10)
        finish_url = reverse("participant_finish")

        def compete(send):
            try:
                barrier.wait()
                return send(Client()).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            saved = pool.submit(compete, lambda client: upload(client, token, 7, contents, operation_id))
            finished = pool.submit(compete, lambda client: client.post(finish_url, **authorization(token)))
            statuses = saved.result(), finished.result()

        self.assertIn(statuses[0], (200, 503))
        self.assertIn(statuses[1], (200, 409, 503))
        inspection.refresh_from_db()
        if inspection.status == Inspection.Status.COMPLETED:
            self.assertEqual(inspection.shot_photos.count(), 8)
        else:
            self.assertEqual(upload(self.client, token, 7, contents, operation_id).status_code, 200)
            self.assertTrue(self.client.post(finish_url, **authorization(token)).json()["completed"])
        self.assertEqual(inspection.shot_photos.count(), 8)
        self.assertEqual(PhotoOperation.objects.filter(inspection=inspection).count(), 1)
