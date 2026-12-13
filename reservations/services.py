from payments.models import Payment


def release_reserved_stock(reservation, material, status):
    """Close a locked active reservation and return its stock."""
    reservation.status = status
    reservation.save(update_fields=['status'])
    material.reserved_qty -= reservation.quantity
    material.save(update_fields=['reserved_qty', 'updated_at'])
    Payment.objects.filter(reservation=reservation, status=Payment.PENDING).update(status=Payment.VOID)
