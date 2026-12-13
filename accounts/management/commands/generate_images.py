from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from materials.models import Material, MaterialImage


class Command(BaseCommand):
    help = "Replace generated listing artwork with representative material photographs."

    def handle(self, *args, **options):
        updated = 0
        for material in Material.objects.select_related('category').exclude(category=None):
            slug = material.category.slug
            photo = Path(settings.BASE_DIR, 'static', 'img', 'categories', f'{slug}.webp')
            if not photo.is_file():
                continue
            generated_names = [
                f'materials/mat_{material.pk}_{suffix}.jpg' for suffix in ('primary', 'alt')
            ]
            with transaction.atomic():
                images = material.images.all()
                generated = images.filter(image__in=generated_names)
                if images.exclude(image__in=generated_names).exists():
                    generated.delete()
                    continue
                image = MaterialImage(material=material, caption='Representative category photo')
                with photo.open('rb') as source:
                    image.image.save(f'category_{slug}_{material.pk}.webp', source, save=True)
                generated.delete()
                updated += 1
        self.stdout.write(self.style.SUCCESS(f'Added representative photos to {updated} listings.'))
