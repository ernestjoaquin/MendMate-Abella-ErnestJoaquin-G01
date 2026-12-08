
from django import forms
from .models import TaskReview


class TaskReviewForm(forms.ModelForm):
    class Meta:
        model = TaskReview
        fields = ["rating", "comment"]

        widgets = {
            "rating": forms.Select(
                attrs={"class": "form-control"}
            ),
            "comment": forms.Textarea(
                attrs={
                    "rows": 4,
                    "maxlength": 500,
                    "placeholder": (
                        "Share your experience working with this Helper..."
                    ),
                    "class": "form-control",
                }
            ),
        }

        labels = {
            "rating": "Rate your experience",
            "comment": "Write your review",
        }
