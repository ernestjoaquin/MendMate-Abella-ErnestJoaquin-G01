from django import forms


class MessageForm(forms.Form):
    body = forms.CharField(
        max_length=2000,
        strip=True,
        widget=forms.Textarea(attrs={
            "rows": 3,
            "placeholder": "Write your message...",
            "class": "form-control",
        })
    )