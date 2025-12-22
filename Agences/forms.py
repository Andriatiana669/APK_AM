from django import forms

class ImportExcelForm(forms.Form):
    """Formulaire pour l'importation Excel."""
    fichier = forms.FileField(
        label="Fichier Excel",
        help_text="Format .xlsx uniquement",
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': '.xlsx,.xls'
        })
    )