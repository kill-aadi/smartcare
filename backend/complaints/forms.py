from django import forms

from core.forms import BootstrapFormMixin


class ComplaintForm(BootstrapFormMixin, forms.Form):
    message = forms.CharField(
        max_length=2000,
        label="What went wrong?",
        widget=forms.Textarea(attrs={"rows": 4}),
    )


class ReplyForm(BootstrapFormMixin, forms.Form):
    reply = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 2}))
