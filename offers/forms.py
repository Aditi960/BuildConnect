from django import forms
from .models import Offer


class OfferForm(forms.ModelForm):
    class Meta:
        model = Offer
        fields = ['offered_price', 'quantity', 'message']
        widgets = {
            'offered_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter offered price per unit (₹)',
                'step': '0.01',
                'min': '0.01',
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter quantity required',
                'min': '1',
            }),
            'message': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Any note or delivery/pickup terms for the seller (optional)...',
            }),
        }
        labels = {
            'offered_price': 'Offered Price per Unit (₹)',
            'quantity': 'Quantity',
            'message': 'Message to Seller',
        }

    def __init__(self, *args, material=None, **kwargs):
        self.material = material
        super().__init__(*args, **kwargs)

    def clean_quantity(self):
        quantity = self.cleaned_data.get('quantity')
        if not quantity or quantity <= 0:
            raise forms.ValidationError('Quantity must be greater than zero.')
        if self.material and quantity > self.material.available_qty:
            raise forms.ValidationError(
                f'Only {self.material.available_qty} {self.material.unit} available in stock.'
            )
        return quantity

    def clean_offered_price(self):
        price = self.cleaned_data.get('offered_price')
        if not price or price <= 0:
            raise forms.ValidationError('Offered price must be greater than zero.')
        return price


class CounterOfferForm(forms.Form):
    counter_price = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0.01,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter counter price per unit (₹)',
            'step': '0.01',
        }),
        label='Counter Price per Unit (₹)'
    )
    seller_message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Explain counter-offer or terms (optional)...',
        }),
        label='Message to Customer'
    )
