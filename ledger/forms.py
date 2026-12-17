from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from .models import ZERO, Account, JournalEntry, JournalLine


class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ["code", "name", "account_type", "parent", "is_group", "is_bank", "is_cash", "is_active", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        self.company = company
        self.fields["parent"].queryset = Account.objects.filter(company=company, is_group=True)

    def clean_code(self):
        code = self.cleaned_data["code"].strip()
        qs = Account.objects.filter(company=self.company, code=code)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("This account code is already used.")
        return code

    def clean(self):
        data = super().clean()
        parent = data.get("parent")
        if parent and data.get("account_type") and parent.account_type != data["account_type"]:
            self.add_error("parent", "Parent group must be of the same account type.")
        return data


class JournalEntryForm(forms.ModelForm):
    class Meta:
        model = JournalEntry
        fields = ["date", "voucher_type", "narration", "reference"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}


class JournalLineForm(forms.ModelForm):
    class Meta:
        model = JournalLine
        fields = ["account", "description", "debit", "credit"]
        widgets = {
            "debit": forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "amount js-debit"}),
            "credit": forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "amount js-credit"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("debit", "credit"):
            self.fields[name].required = False
            # Show blank instead of 0.00 on the side of the line that isn't used.
            if not self.instance.pk or not getattr(self.instance, name):
                self.initial[name] = None
                self.fields[name].initial = None

    def clean(self):
        data = super().clean()
        dr, cr = data.get("debit") or ZERO, data.get("credit") or ZERO
        if dr and cr:
            raise forms.ValidationError("Enter either a debit or a credit on a line, not both.")
        if data.get("account") and not dr and not cr:
            raise forms.ValidationError("Enter an amount.")
        data["debit"], data["credit"] = dr, cr
        return data


class BaseLineFormSet(BaseInlineFormSet):
    def __init__(self, *args, company, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Account.objects.filter(company=company, is_group=False, is_active=True)
        for form in self.forms:
            form.fields["account"].queryset = qs
        self.empty_form.fields["account"].queryset = qs

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        dr = cr = ZERO
        count = 0
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE") or not form.cleaned_data.get("account"):
                continue
            count += 1
            dr += form.cleaned_data["debit"]
            cr += form.cleaned_data["credit"]
        if count < 2:
            raise forms.ValidationError("Enter at least two lines.")
        if dr != cr:
            raise forms.ValidationError(f"Entry is not balanced: debits {dr:,.2f} vs credits {cr:,.2f}.")


JournalLineFormSet = inlineformset_factory(
    JournalEntry, JournalLine, form=JournalLineForm, formset=BaseLineFormSet, extra=2, can_delete=True,
)
