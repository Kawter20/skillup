from django import forms


class ContactForm(forms.Form):
    nom = forms.CharField(max_length=100)
    email = forms.EmailField()
    sujet = forms.ChoiceField(choices=[(s, s) for s in ("Question générale", "Problème de compte", "Certificat", "Devenir formateur", "Autre")])
    message = forms.CharField(widget=forms.Textarea)
