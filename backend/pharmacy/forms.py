from django import forms

from accounts.forms import NewAccountFieldsMixin
from core.forms import BootstrapFormMixin
from pharmacy.models import Pharmacy


class PharmacyCreateForm(BootstrapFormMixin, NewAccountFieldsMixin, forms.ModelForm):
    class Meta:
        model = Pharmacy
        fields = ["name", "phone"]

    def _post_clean(self):
        # create_pharmacy() sets user, hospital and email.
        pass


class AcceptRequestForm(BootstrapFormMixin, forms.Form):
    amount = forms.DecimalField(
        max_digits=8,
        decimal_places=2,
        label="Price (₹)",
        error_messages={"required": "Enter the price before accepting."},
    )
