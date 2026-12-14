from django import forms
from django.conf import settings
from django.db.models import Max

from comptes.widgets import FichierSansLien

from catalogue.models import Formation
from cours.models import Lecon, Module
from evaluations.models import Devoir, Quiz, Remise, TypeQuiz

DATE_LOCALE = forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


def _prochain_ordre(queryset):
    return (queryset.aggregate(m=Max("ordre"))["m"] or 0) + 1


TAILLE_MAX_COUVERTURE = 3 * 1024 * 1024  # 3 Mo
FORMATS_COUVERTURE = ("JPEG", "PNG", "WEBP")


class FormationForm(forms.ModelForm):
    class Meta:
        model = Formation
        fields = ["titre", "description", "niveau", "duree", "categorie", "image"]
        labels = {"duree": "Durée (heures)", "categorie": "Catégorie", "image": "Image de couverture"}
        help_texts = {"image": "JPEG, PNG ou WebP, 3 Mo maximum. Format conseillé : paysage (par exemple 800 × 400)."}
        widgets = {"image": FichierSansLien(attrs={"accept": "image/jpeg,image/png,image/webp"})}

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and hasattr(image, "image"):  # nouveau fichier téléversé (déjà vérifié comme image par Django)
            if image.image.format not in FORMATS_COUVERTURE:
                raise forms.ValidationError("Format refusé : utilisez une image JPEG, PNG ou WebP.")
            if image.size > TAILLE_MAX_COUVERTURE:
                raise forms.ValidationError("Image trop volumineuse (3 Mo maximum).")
        return image


class ModuleForm(forms.ModelForm):
    class Meta:
        model = Module
        fields = ["titre", "ordre"]

    def __init__(self, *args, formation, **kwargs):
        super().__init__(*args, **kwargs)
        self.formation = formation
        if not self.instance.pk:
            self.fields["ordre"].initial = _prochain_ordre(formation.modules)

    def clean_ordre(self):
        ordre = self.cleaned_data["ordre"]
        if self.formation.modules.filter(ordre=ordre).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Un module porte déjà ce numéro d'ordre.")
        return ordre


class LeconForm(forms.ModelForm):
    class Meta:
        model = Lecon
        fields = ["titre", "module", "type_contenu", "url_contenu", "description", "duree_estimee", "ordre"]
        labels = {"url_contenu": "Lien de la vidéo ou du fichier", "duree_estimee": "Durée estimée (min)"}

    def __init__(self, *args, formation, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["module"].queryset = formation.modules.all()
        self.fields["module"].label_from_instance = lambda m: f"Module {m.ordre} : {m.titre}"

    def clean(self):
        donnees = super().clean()
        module, ordre = donnees.get("module"), donnees.get("ordre")
        if module and ordre is not None and module.lecons.filter(ordre=ordre).exclude(pk=self.instance.pk).exists():
            self.add_error("ordre", "Une leçon porte déjà ce numéro dans ce module.")
        return donnees


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ["titre", "type_quiz", "module", "duree", "note_minimale"]
        labels = {"type_quiz": "Type", "duree": "Durée (min)", "note_minimale": "Note minimale (/20)"}
        help_texts = {"module": "Obligatoire pour un quiz de module ; vide pour l'examen final."}

    def __init__(self, *args, formation, **kwargs):
        super().__init__(*args, **kwargs)
        self.formation = formation
        self.fields["module"].queryset = formation.modules.all()
        self.fields["module"].required = False
        self.fields["module"].label_from_instance = lambda m: f"Module {m.ordre} : {m.titre}"

    def clean(self):
        donnees = super().clean()
        type_quiz, module = donnees.get("type_quiz"), donnees.get("module")
        if type_quiz == TypeQuiz.MODULE and not module:
            self.add_error("module", "Choisissez le module de ce quiz.")
        if type_quiz == TypeQuiz.EXAMEN_FINAL:
            donnees["module"] = None
            if self.formation.quiz.filter(type_quiz=TypeQuiz.EXAMEN_FINAL).exclude(pk=self.instance.pk).exists():
                self.add_error("type_quiz", "Cette formation a déjà un examen final.")
        return donnees

    def save(self, commit=True):
        quiz = super().save(commit=False)
        quiz.formation = self.formation
        quiz.module = self.cleaned_data.get("module")
        if commit:
            quiz.save()
        return quiz


class QuestionForm(forms.Form):
    enonce = forms.CharField(label="Énoncé", widget=forms.Textarea(attrs={"rows": 3}))
    reponse1 = forms.CharField(label="Réponse 1", max_length=300)
    reponse2 = forms.CharField(label="Réponse 2", max_length=300)
    reponse3 = forms.CharField(label="Réponse 3 (facultative)", max_length=300, required=False)
    reponse4 = forms.CharField(label="Réponse 4 (facultative)", max_length=300, required=False)
    bonne = forms.ChoiceField(label="Bonne réponse", choices=[("1", "Réponse 1"), ("2", "Réponse 2"), ("3", "Réponse 3"), ("4", "Réponse 4")], widget=forms.RadioSelect)

    def clean(self):
        donnees = super().clean()
        bonne = donnees.get("bonne")
        if bonne and not (donnees.get(f"reponse{bonne}") or "").strip():
            self.add_error("bonne", "La bonne réponse doit être renseignée.")
        return donnees

    def reponses(self):
        d = self.cleaned_data
        return [(d[f"reponse{i}"].strip(), str(i) == d["bonne"]) for i in range(1, 5) if (d.get(f"reponse{i}") or "").strip()]


class DevoirForm(forms.ModelForm):
    class Meta:
        model = Devoir
        fields = ["titre", "module", "consigne", "fichier_sujet", "date_limite", "bareme", "format_accepte"]
        widgets = {"date_limite": DATE_LOCALE, "consigne": forms.Textarea(attrs={"rows": 5}),
                   "fichier_sujet": FichierSansLien(attrs={"accept": "application/pdf,.pdf"})}
        labels = {"bareme": "Barème (/20)", "format_accepte": "Format accepté pour les remises", "fichier_sujet": "Sujet du devoir (PDF, facultatif)"}
        help_texts = {"fichier_sujet": "Choisissez un fichier PDF sur votre ordinateur (10 Mo maximum). Les apprenants pourront l'ouvrir."}

    def clean_fichier_sujet(self):
        fichier = self.cleaned_data.get("fichier_sujet")
        if fichier and hasattr(fichier, "content_type"):  # nouveau fichier téléversé
            if not fichier.name.lower().endswith(".pdf"):
                raise forms.ValidationError("Format refusé : le sujet doit être un fichier PDF.")
            if fichier.size > settings.TAILLE_MAX_DEVOIR:
                raise forms.ValidationError("Fichier trop volumineux (10 Mo maximum).")
            debut = fichier.read(5)
            fichier.seek(0)
            if debut != b"%PDF-":
                raise forms.ValidationError("Ce fichier n'est pas un vrai PDF.")
        return fichier

    def __init__(self, *args, formation, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["module"].queryset = formation.modules.all()
        self.fields["module"].label_from_instance = lambda m: f"Module {m.ordre} : {m.titre}"
        self.fields["date_limite"].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]


class CorrectionForm(forms.ModelForm):
    class Meta:
        model = Remise
        fields = ["note", "commentaire"]
        widgets = {"commentaire": forms.Textarea(attrs={"rows": 4})}

    def clean_note(self):
        note = self.cleaned_data["note"]
        if note is None:
            raise forms.ValidationError("Saisissez une note.")
        if not 0 <= note <= 20:
            raise forms.ValidationError("La note doit être comprise entre 0 et 20.")
        return note
