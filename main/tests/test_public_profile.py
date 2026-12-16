from datetime import date
from importlib import import_module

from django.apps import apps
from django.core.cache import cache
from django.db import connection
from django.test import TestCase

from main.models import Education, Experience, Profile, Project, SiteSettings


class PublicProfileTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_existing_portfolio_updates_both_languages_and_keeps_other_jobs(self):
        settings = SiteSettings.load()
        settings.set_current_language("en")
        settings.availability_text = "Available for Summer 2026 internships"
        settings.save()
        settings.set_current_language("fr")
        settings.availability_text = "Disponible pour les stages de l'été 2026"
        settings.save()
        Experience.objects.create(
            company="Polytechnique Montréal — SWAT Lab", job_title="AI Research Intern",
            start_date=date(2026, 3, 1), is_current=True,
        )
        other = Experience.objects.create(
            company="Another employer", job_title="AI Research Intern",
            start_date=date(2026, 3, 1), is_current=True,
        )
        Education.objects.create(
            institution="Concordia University", degree="Software Engineering",
            start_date=date(2026, 9, 1), end_date=date(2030, 6, 1),
        )
        Project.objects.create(
            title="VerifIA", start_date="2026-03", created_date=date(2026, 3, 1),
        )
        self.assertContains(self.client.get("/en/"), "2026 → 2030")
        self.assertContains(self.client.get("/fr/"), "2026 → 2030")

        migration = import_module("main.migrations.0016_summer_2027")
        with self.captureOnCommitCallbacks(execute=True):
            migration.update_career(apps, connection.schema_editor())
        for language, available in (("en", "Summer 2027"), ("fr", "été 2027")):
            page = self.client.get(f"/{language}/")
            self.assertContains(page, available)
            self.assertContains(page, "2026 → 2029")
            self.assertContains(page, "2026-03 → 2026-05")
            self.assertContains(page, "[2026-03 → 2026-05]")
            self.assertContains(page, 'href="/resume.pdf"')
            self.assertNotContains(page, "2030")
        other.refresh_from_db()
        self.assertTrue(other.is_current)
        self.assertIsNone(other.end_date)

    def test_resume_and_legacy_bookmark_use_the_bundled_pdf(self):
        Profile.objects.create(resume="resume/Amir_Ghadimi_Resume.pdf")
        for path in ("/resume.pdf", "/media/resume/Amir_Ghadimi_Resume.pdf"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response["Content-Type"], "application/pdf")
            self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF-"))

    def test_new_admin_upload_wins(self):
        settings = SiteSettings.load()
        settings.resume_file = "resume/new.pdf"
        settings.save()
        self.assertRedirects(
            self.client.get("/resume.pdf"), "/media/resume/new.pdf",
            fetch_redirect_response=False,
        )
