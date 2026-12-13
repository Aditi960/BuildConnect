from django import forms
from .models import Material, Category


class MaterialForm(forms.ModelForm):
    class Meta:
        model = Material
        fields = [
            'name', 'category', 'description', 'condition',
            'quantity', 'unit', 'price_per_unit', 'pricing', 'location', 'latitude', 'longitude',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Material name'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Describe the material...'}),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'unit': forms.Select(attrs={'class': 'form-select'}),
            'price_per_unit': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'City / locality'}),
        }


    def clean(self):
        data = super().clean()
        if (data.get('latitude') is None) != (data.get('longitude') is None):
            raise forms.ValidationError("Enter both pickup coordinates or leave both blank.")
        return data

    def clean_quantity(self):
        quantity = self.cleaned_data['quantity']
        minimum = self.instance.reserved_qty + self.instance.sold_qty
        if quantity < max(1, minimum):
            raise forms.ValidationError(f'Quantity must be at least {max(1, minimum)}.')
        return quantity


class SearchFilterForm(forms.Form):
    CONDITION_CHOICES = [('', 'Any Condition')] + list(Material.CONDITION_CHOICES)

    q = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search materials...',
        }),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        required=False,
        empty_label='All Categories',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    min_price = forms.DecimalField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Min price',
            'step': '0.01',
        }),
    )
    max_price = forms.DecimalField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Max price',
            'step': '0.01',
        }),
    )
    condition = forms.ChoiceField(
        choices=CONDITION_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    min_quantity = forms.IntegerField(
        required=False,
        min_value=0,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Min qty available',
        }),
    )
    location = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Location / city',
        }),
    )
