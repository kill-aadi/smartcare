from django import forms

from core.forms import BootstrapFormMixin


class PrescriptionForm(BootstrapFormMixin, forms.Form):
    symptoms = forms.CharField(max_length=2000, widget=forms.Textarea(attrs={"rows": 2}))
    diagnosis = forms.CharField(max_length=200)
    notes = forms.CharField(
        max_length=2000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="Advice for the patient (optional).",
    )


class PrescriptionItemForm(BootstrapFormMixin, forms.Form):
    medicine = forms.CharField(max_length=120)
    dosage = forms.CharField(
        max_length=60, widget=forms.TextInput(attrs={"placeholder": "1 tablet"})
    )
    frequency = forms.CharField(
        max_length=60, widget=forms.TextInput(attrs={"placeholder": "twice a day"})
    )
    duration = forms.CharField(
        max_length=60, widget=forms.TextInput(attrs={"placeholder": "5 days"})
    )


# Extra rows the doctor leaves completely blank are skipped (Django's empty_permitted).
PrescriptionItemFormSet = forms.formset_factory(PrescriptionItemForm, extra=1)
ITEMS_PREFIX = "items"
