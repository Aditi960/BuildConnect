from django import forms
from .models import Payment


class PaymentForm(forms.Form):
    METHOD_CHOICES = [
        (Payment.RAZORPAY, 'Razorpay Online (UPI / Cards / NetBanking)'),
        (Payment.CASH, 'Cash on Collection (Pay at pickup site)'),
    ]

    method = forms.ChoiceField(
        choices=METHOD_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        initial=Payment.RAZORPAY,
        label='Payment Method'
    )
