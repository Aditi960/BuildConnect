"""
Razorpay Payment Gateway helper module for BuildConnect.
Encapsulates client initialization, order creation, and HMAC-SHA256 signature verification.
"""

from decimal import Decimal
import razorpay
from django.conf import settings


REQUEST_TIMEOUT = (3, 5)


def is_razorpay_configured() -> bool:
    """Return True when both Razorpay Key ID and Key Secret are configured."""
    return bool(getattr(settings, 'RAZORPAY_KEY_ID', '') and getattr(settings, 'RAZORPAY_KEY_SECRET', ''))


def get_razorpay_client():
    """Return an authenticated Razorpay SDK client or raise ValueError if unconfigured."""
    if not is_razorpay_configured():
        raise ValueError('Razorpay API credentials (RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET) are not configured.')
    return razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


def to_paise(amount_inr: Decimal) -> int:
    """Convert an INR Decimal amount to integer paise (100 paise = ₹1)."""
    paise = int((Decimal(amount_inr) * Decimal('100')).quantize(Decimal('1')))
    if paise <= 0:
        raise ValueError('Payment amount must be greater than zero.')
    return paise


def create_razorpay_order(amount_inr: Decimal, receipt: str, currency: str, notes: dict | None = None, recover: bool = False) -> dict:
    """Create a Razorpay order and return the order payload."""
    client = get_razorpay_client()
    if recover:
        orders = client.order.all({'receipt': receipt}, timeout=REQUEST_TIMEOUT)['items']
        for order in orders:
            if order['receipt'] == receipt:
                return order

    payload = {
        'amount': to_paise(amount_inr),
        'currency': currency,
        'receipt': receipt[:40],
        'notes': notes or {},
    }
    return client.order.create(data=payload, timeout=REQUEST_TIMEOUT)


def verify_razorpay_signature(razorpay_order_id: str, razorpay_payment_id: str, razorpay_signature: str) -> bool:
    """Verify Razorpay Checkout payment signature using HMAC-SHA256."""
    if not (razorpay_order_id and razorpay_payment_id and razorpay_signature):
        return False
    client = get_razorpay_client()
    try:
        client.utility.verify_payment_signature({
            'razorpay_order_id': razorpay_order_id,
            'razorpay_payment_id': razorpay_payment_id,
            'razorpay_signature': razorpay_signature,
        })
        return True
    except razorpay.errors.SignatureVerificationError:
        return False
