from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
from reservations.models import Reservation
from reservations.services import release_reserved_stock
from materials.models import Material
from notifications.utils import send_notification


class Command(BaseCommand):
    help = 'Expires active unpaid reservations older than 48 hours and returns stock to available pool.'

    def handle(self, *args, **options):
        now = timezone.now()
        expired_reservations = Reservation.objects.filter(
            status=Reservation.ACTIVE,
            expires_at__lte=now
        )

        count = 0
        for res in expired_reservations:
            with transaction.atomic():
                locked_res = Reservation.objects.select_for_update().get(pk=res.pk)
                if (
                    locked_res.status == Reservation.ACTIVE
                    and locked_res.expires_at <= now
                ):
                    material = Material.objects.select_for_update().get(pk=locked_res.material_id)
                    release_reserved_stock(locked_res, material, Reservation.EXPIRED)

                    # Send notification to customer
                    send_notification(
                        recipient=locked_res.customer,
                        notification_type='RESERVATION_CANCELLED',
                        title=f'Reservation #{locked_res.pk} Expired',
                        message=f'Your reservation for {material.name} has expired as payment was not completed within 48 hours.',
                        link=f'/reservations/{locked_res.pk}/'
                    )

                    # Send notification to seller
                    send_notification(
                        recipient=material.seller,
                        notification_type='RESERVATION_CANCELLED',
                        title=f'Reservation #{locked_res.pk} Expired',
                        message=f'Reservation #{locked_res.pk} for {material.name} by {locked_res.customer.username} has expired. Stock ({locked_res.quantity} {material.unit}) is released.',
                        link=f'/reservations/{locked_res.pk}/'
                    )

                    count += 1

        self.stdout.write(self.style.SUCCESS(f'Successfully processed {count} expired reservation(s).'))
