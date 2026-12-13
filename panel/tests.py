from datetime import timedelta
from hashlib import sha256
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Inspection


class PanelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.operator = users.create_user("operator-test", password="Panel-test-only!1", is_staff=True)
        cls.viewer = users.create_user("viewer-test", password="Panel-test-only!1")
        call_command("seed_panel", verbosity=0)

    def test_panel_requires_staff_login(self):
        login = reverse("login")
        dashboard = reverse("dashboard")
        inspection = Inspection.objects.first()
        detail = reverse("inspection_detail", args=[inspection.pk])
        for url in (dashboard, detail):
            self.assertRedirects(self.client.get(url), f"{login}?next={url}")

        credentials = {"username": self.viewer.username, "password": "Panel-test-only!1"}
        self.assertContains(self.client.post(login, credentials), 'id="login-error"')
        self.client.force_login(self.viewer)
        self.assertRedirects(self.client.get(dashboard), f"{login}?next={dashboard}")
        self.client.logout()

        credentials["username"] = self.operator.username
        self.assertRedirects(self.client.post(login, credentials), dashboard)
        self.assertContains(self.client.get(dashboard), "Wyszukaj po numerze polisy lub rejestracji")
        self.assertContains(self.client.get(detail), inspection.policy)
        self.assertRedirects(self.client.post(reverse("logout")), login)
        self.assertRedirects(self.client.get(dashboard), f"{login}?next={dashboard}")

    def test_only_administrators_can_add_panel_accounts(self):
        users = get_user_model().objects
        admin = users.create_superuser("administrator-test", password="Admin-test-only!1")
        accounts = reverse("account_admin:auth_user_changelist")
        add_account = reverse("account_admin:auth_user_add")
        admin_login = reverse("account_admin:login")
        dashboard = reverse("dashboard")
        password = "New-operator-test-only!1"
        account = {
            "username": "new-operator-test",
            "usable_password": "true",
            "password1": password,
            "password2": password,
            "is_staff": "on",
        }

        self.assertRedirects(self.client.get(accounts), f"{admin_login}?next={accounts}")
        self.client.force_login(self.operator)
        self.assertNotContains(self.client.get(dashboard), accounts)
        self.assertRedirects(self.client.post(add_account, account), f"{admin_login}?next={add_account}")
        self.assertFalse(users.filter(username=account["username"]).exists())
        self.client.logout()
        self.assertContains(self.client.post(admin_login, {
            "username": self.operator.username, "password": "Panel-test-only!1",
        }), "Zaloguj się kontem administratora.")

        self.client.force_login(admin)
        self.assertContains(self.client.get(dashboard), accounts)
        form = self.client.get(add_account).context["adminform"].form
        self.assertTrue(form["is_staff"].value())
        response = self.client.post(add_account, account)
        operator = users.get(username=account["username"])
        self.assertRedirects(response, reverse("account_admin:auth_user_change", args=[operator.pk]))
        self.assertTrue(operator.is_staff)
        self.assertFalse(operator.is_superuser)
        self.client.logout()
        self.assertRedirects(self.client.post(reverse("login"), {
            "username": operator.username, "password": password,
        }), dashboard)

    def test_dashboard_filters_and_local_creation(self):
        self.client.force_login(self.operator)
        dashboard = reverse("dashboard")
        response = self.client.get(dashboard, {"q": "TEST 02", "status": "w-trakcie", "period": "month"})
        self.assertEqual([row.policy for row in response.context["inspections"]], ["DEMO-02"])
        self.assertIn("no-store", response["Cache-Control"])

        response = self.client.get(dashboard, {"status": "wygasla"})
        self.assertContains(response, "DEMO-05")
        self.assertNotContains(response, "DEMO-02")

        response = self.client.get(dashboard, {"status": Inspection.Status.COMPLETED})
        self.assertEqual([row.policy for row in response.context["inspections"]], ["DEMO-03", "DEMO-04", "DEMO-07"])
        self.assertEqual(response.context["status_options"][1:], Inspection.Status.choices)
        self.assertContains(response, "Wykonana")
        self.assertNotContains(response, "Oczekuje na eksport")
        self.assertNotContains(response, "Wyeksportowana")

        creation_request = response.context["form"]["creation_request"].value()
        ledger = {
            "policy": "qa-001", "vehicle": "Fikcyjne auto", "registration": "test qa",
            "creation_request": creation_request,
        }
        self.assertContains(self.client.post(dashboard, {**ledger, "duration": 99}), "errorlist")
        self.assertFalse(Inspection.objects.filter(policy="QA-001").exists())
        self.assertTemplateUsed(self.client.post(dashboard, {**ledger, "duration": 5}), "panel/created.html")
        record = Inspection.objects.get(policy="QA-001")
        self.assertEqual(record.registration, "TEST QA")
        self.assertEqual(record.expires_at - record.created_at, timedelta(days=5))
        self.assertEqual(record.status, Inspection.Status.NEW)
        self.assertLessEqual(record.created_at, timezone.now())

    def test_creation_checks_lengths_after_uppercasing_identifiers(self):
        self.client.force_login(self.operator)
        dashboard = reverse("dashboard")
        form = self.client.get(dashboard).context["form"]
        fields = {
            "policy": "qa-001", "vehicle": "Fikcyjne auto", "registration": "test qa",
            "duration": 5, "creation_request": form["creation_request"].value(),
        }
        initial_count = Inspection.objects.count()

        for field in ("policy", "registration"):
            with self.subTest(field=field):
                limit = Inspection._meta.get_field(field).max_length
                response = self.client.post(dashboard, {**fields, field: "ß" * limit})
                self.assertTemplateUsed(response, "panel/dashboard.html")
                self.assertTrue(response.context["form"].has_error(field, "max_length"))
                self.assertEqual(Inspection.objects.count(), initial_count)

        response = self.client.post(dashboard, {**fields, "policy": "ß" * 20, "registration": "ß" * 10})
        self.assertTemplateUsed(response, "panel/created.html")
        inspection = Inspection.objects.get(vehicle=fields["vehicle"])
        self.assertEqual(inspection.policy, "SS" * 20)
        self.assertEqual(inspection.registration, "SS" * 10)

    def test_share_links_are_unique_and_retries_reuse_the_case(self):
        self.client.force_login(self.operator)
        dashboard = reverse("dashboard")
        first_form = self.client.get(dashboard).context["form"]
        first_fields = {
            "policy": "LINK-01", "vehicle": "Fikcyjne auto 01", "registration": "TEST LINK 01",
            "duration": 5, "creation_request": first_form["creation_request"].value(),
        }
        self.assertContains(self.client.post(dashboard, {**first_fields, "creation_request": "invalid"}), "errorlist")
        self.assertFalse(Inspection.objects.filter(policy="LINK-01").exists())
        first = self.client.post(dashboard, first_fields)
        inspection = first.context["inspection"]
        detail_url = reverse("inspection_detail", args=[inspection.pk])
        self.assertContains(first, "Kopiuj link")
        self.assertIn("no-store", first["Cache-Control"])
        self.assertEqual(first["Referrer-Policy"], "no-referrer")
        first_address = urlsplit(first.context["inspection_url"])
        self.assertEqual(first_address.path, reverse("participant_inspection"))
        self.assertFalse(first_address.query)
        self.assertEqual(len(first_address.fragment), 64)
        saved_digest = Inspection.objects.get(policy="LINK-01").token_hash
        self.assertTrue(saved_digest == sha256(first_address.fragment.encode("ascii")).hexdigest())

        detail = self.client.get(detail_url)
        self.assertTrue(detail.context["inspection_url"] == first.context["inspection_url"])
        self.assertContains(detail, "Kopiuj link")
        self.assertContains(detail, "Otwórz link do inspekcji")
        self.assertIn("no-store", detail["Cache-Control"])
        self.assertEqual(detail["Referrer-Policy"], "no-referrer")

        # Older rows kept only the digest. A retry of the original form can restore the seed.
        Inspection.objects.filter(pk=inspection.pk).update(link_seed=None)
        self.assertContains(self.client.get(detail_url), "Link do inspekcji jest niedostępny w podglądzie.")
        retry = self.client.post(dashboard, first_fields)
        self.assertTrue(retry.context["inspection_url"] == first.context["inspection_url"])
        self.assertTrue(self.client.get(detail_url).context["inspection_url"] == first.context["inspection_url"])
        self.assertEqual(Inspection.objects.filter(policy="LINK-01").count(), 1)
        self.assertContains(self.client.post(dashboard, {**first_fields, "policy": "INNA"}), "errorlist")
        self.assertFalse(Inspection.objects.filter(policy="INNA").exists())

        second_form = self.client.get(dashboard).context["form"]
        second = self.client.post(dashboard, {
            **first_fields, "policy": "LINK-02", "vehicle": "Fikcyjne auto 02",
            "creation_request": second_form["creation_request"].value(),
        })
        second_address = urlsplit(second.context["inspection_url"])
        self.assertTrue(first_address.fragment != second_address.fragment)

        participant = Client()
        self.assertRedirects(participant.get(detail_url), f"{reverse('login')}?next={detail_url}")
        endpoint = reverse("participant_inspection_data")
        landing = participant.get(first_address.path)
        self.assertNotContains(landing, "Fikcyjne auto")
        self.assertEqual(landing["Referrer-Policy"], "no-referrer")
        self.assertEqual(participant.get(endpoint).status_code, 404)
        self.assertEqual(participant.get(endpoint, HTTP_AUTHORIZATION="Bearer " + "0" * 64).status_code, 404)
        first_auth = {"HTTP_AUTHORIZATION": "Bearer " + first_address.fragment}
        second_auth = {"HTTP_AUTHORIZATION": "Bearer " + second_address.fragment}
        first_case = participant.get(endpoint, {"case": "LINK-02"}, **first_auth)
        self.assertEqual(first_case.json()["vehicle"], "Fikcyjne auto 01")
        self.assertEqual(participant.get(endpoint, **second_auth).json()["vehicle"], "Fikcyjne auto 02")
        self.assertIn("no-store", first_case["Cache-Control"])
        self.assertEqual(first_case["Referrer-Policy"], "no-referrer")
        self.assertEqual(participant.post(endpoint, **first_auth).status_code, 405)

        expiry = Inspection.objects.get(policy="LINK-01").expires_at
        with patch("panel.views.timezone.now", return_value=expiry):
            expired = participant.get(endpoint, **first_auth)
            expired_detail = self.client.get(detail_url)
        self.assertNotContains(expired, "Fikcyjne auto 01", status_code=404)
        self.assertContains(expired_detail, "Link do inspekcji wygasł.")
        self.assertIsNone(expired_detail.context["inspection_url"])

    def test_login_and_new_inspection_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("login")).status_code, 403)
        client.force_login(self.operator)
        self.assertEqual(client.post(reverse("dashboard")).status_code, 403)

    def test_seed_panel_adds_link_to_existing_open_demo(self):
        self.client.force_login(self.operator)
        demo = Inspection.objects.get(policy="DEMO-01")
        Inspection.objects.filter(pk=demo.pk).update(link_seed=None, token_hash=None)
        expiry = demo.expires_at
        detail_url = reverse("inspection_detail", args=[demo.pk])

        call_command("seed_panel", verbosity=0)
        detail = self.client.get(detail_url)
        self.assertContains(detail, "Kopiuj link")
        address = urlsplit(detail.context["inspection_url"])
        authorization = {"HTTP_AUTHORIZATION": "Bearer " + address.fragment}
        participant = Client().get(reverse("participant_inspection_data"), **authorization)
        self.assertEqual(participant.json()["registration"], demo.registration)

        call_command("seed_panel", verbosity=0)
        self.assertTrue(self.client.get(detail_url).context["inspection_url"] == detail.context["inspection_url"])
        demo.refresh_from_db()
        self.assertEqual(demo.expires_at, expiry)
        self.assertIsNone(Inspection.objects.get(policy="DEMO-05").token_hash)
