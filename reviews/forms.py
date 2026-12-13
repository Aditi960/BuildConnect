from django import forms
from .models import Review


class ReviewForm(forms.ModelForm):
    RATING_CHOICES = [
        (5, '★★★★★ (5 - Excellent)'),
        (4, '★★★★☆ (4 - Good)'),
        (3, '★★★☆☆ (3 - Average)'),
        (2, '★★☆☆☆ (2 - Poor)'),
        (1, '★☆☆☆☆ (1 - Terrible)'),
    ]

    rating = forms.ChoiceField(
        choices=RATING_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='Rating'
    )

    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Describe material quality, pickup experience, and seller cooperation...',
            }),
        }
        labels = {
            'comment': 'Feedback & Review',
        }
