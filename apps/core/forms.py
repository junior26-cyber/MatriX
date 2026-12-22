from django import forms


class PeriodeRapportForm(forms.Form):
    debut = forms.DateField(required=False, label="Du", widget=forms.DateInput(attrs={"type": "date"}))
    fin = forms.DateField(required=False, label="Au", widget=forms.DateInput(attrs={"type": "date"}))
