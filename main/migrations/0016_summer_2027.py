from datetime import date

from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key
from django.db import migrations, models, transaction
from parler.cache import get_translation_cache_key


def update_career(apps, schema_editor):
    """Correct only the old portfolio entries. Preserve unrelated admin edits."""
    db = schema_editor.connection.alias
    copy = apps.get_model("main", "SiteSettingsTranslation")
    keys = []
    for lang, current, updated in (
        ("en", "Available for Summer 2026 internships", "Available for Summer 2027 internships"),
        ("fr", "Disponible pour les stages de l'été 2026", "Disponible pour un stage à l’été 2027"),
        ("fr", "Disponible pour les stages de l’été 2026", "Disponible pour un stage à l’été 2027"),
    ):
        if copy.objects.using(db).filter(
            master_id=1, language_code=lang, availability_text=current
        ).update(availability_text=updated):
            keys.append(get_translation_cache_key(copy, 1, lang))

    apps.get_model("main", "Experience").objects.using(db).filter(
        translations__company__startswith="Polytechnique Montréal",
        translations__job_title="AI Research Intern",
        start_date__year=2026, start_date__month=3, end_date__isnull=True,
    ).update(is_current=False, end_date=date(2026, 5, 31))

    apps.get_model("main", "Education").objects.using(db).filter(
        translations__institution="Concordia University",
        start_date__year=2026, end_date__year=2030,
    ).update(end_date=date(2029, 6, 1))

    apps.get_model("main", "Project").objects.using(db).filter(
        translations__title="VerifIA", start_date="2026-03", end_date="",
    ).update(end_date="2026-05")

    keys.extend(
        make_template_fragment_key(name, [lang])
        for name in ("home.career", "home.projects")
        for lang in ("en", "fr")
    )
    transaction.on_commit(lambda: cache.delete_many(keys), using=db, robust=True)


class Migration(migrations.Migration):
    dependencies = [("main", "0015_sitesettings_sitesettingstranslation")]

    operations = [
        migrations.AlterField(
            model_name="sitesettingstranslation",
            name="availability_text",
            field=models.CharField(
                default="Available for Summer 2027 internships",
                help_text="Shown in the hero status badge and contact section.",
                max_length=120,
            ),
        ),
        migrations.RunPython(update_career, migrations.RunPython.noop),
    ]
