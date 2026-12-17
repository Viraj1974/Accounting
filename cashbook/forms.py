import datetime
from decimal import Decimal

from django import forms
from django.db.models import Q

from ledger.models import Account

KIND_LABELS = {
    "receipt": ("Receive into", "Received from (account credited)"),
    "payment": ("Pay from", "Paid to (account debited)"),
    "contra": ("Transfer from", "Transfer to"),
}


class CashVoucherForm(forms.Form):
    date = forms.DateField(initial=datetime.date.today, widget=forms.DateInput(attrs={"type": "date"}))
    cash_account = forms.ModelChoiceField(queryset=Account.objects.none())
    counter_account = forms.ModelChoiceField(queryset=Account.objects.none())
    amount = forms.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal("0.01"),
                                widget=forms.NumberInput(attrs={"step": "0.01", "class": "amount"}))
    payee = forms.CharField(max_length=200, required=False, label="Payer / payee")
    reference = forms.CharField(max_length=100, required=False, help_text="Cheque no., receipt no., etc.")
    narration = forms.CharField(max_length=255)

    def __init__(self, *args, company, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind
        postable = Account.objects.filter(company=company, is_group=False, is_active=True)
        cash = postable.filter(Q(is_bank=True) | Q(is_cash=True))
        self.fields["cash_account"].queryset = cash
        self.fields["counter_account"].queryset = cash if kind == "contra" else postable.exclude(
            Q(is_bank=True) | Q(is_cash=True)
        )
        self.fields["cash_account"].label, self.fields["counter_account"].label = KIND_LABELS[kind]

    def clean(self):
        data = super().clean()
        if data.get("cash_account") and data.get("cash_account") == data.get("counter_account"):
            raise forms.ValidationError("The two accounts must be different.")
        return data


class CashBookFilterForm(forms.Form):
    account = forms.ModelChoiceField(queryset=Account.objects.none(), empty_label=None)
    date_from = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["account"].queryset = Account.objects.filter(
            Q(is_bank=True) | Q(is_cash=True), company=company, is_group=False
        )
