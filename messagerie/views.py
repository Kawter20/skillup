from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import MessageForm, ReponseForm
from .models import Message, Notification, TypeNotification
from .services import destinataires_autorises, envoyer


@login_required
def boite(request):
    utilisateur = request.user
    tous = Message.objects.filter(Q(expediteur=utilisateur) | Q(destinataire=utilisateur)).select_related("expediteur", "destinataire").order_by("-date")
    conversations = {}
    for m in tous:
        autre = m.destinataire if m.expediteur_id == utilisateur.id else m.expediteur
        c = conversations.setdefault(autre.id, {"autre": autre, "dernier": m, "non_lus": 0})
        if m.destinataire_id == utilisateur.id and not m.lu:
            c["non_lus"] += 1
    return render(request, "messagerie/boite.html", {"conversations": list(conversations.values())})


@login_required
def conversation(request, user_id):
    autre = get_object_or_404(get_user_model(), pk=user_id)
    fil = Message.objects.filter(Q(expediteur=request.user, destinataire=autre) | Q(expediteur=autre, destinataire=request.user)).select_related("expediteur")
    autorise = destinataires_autorises(request.user).filter(pk=autre.pk).exists()
    if not autorise and not fil.exists():
        return redirect("messagerie:boite")  # aucune relation : pas de conversation
    form = ReponseForm(request.POST or None)
    if request.method == "POST":
        if not autorise:
            messages.error(request, "Vous ne pouvez plus écrire à cet utilisateur.")
        elif form.is_valid():
            envoyer(request.user, autre, form.cleaned_data["contenu"])
            return redirect("messagerie:conversation", user_id=autre.pk)
    fil.filter(destinataire=request.user, lu=False).update(lu=True)
    return render(request, "messagerie/conversation.html", {"autre": autre, "fil": list(fil), "form": form, "autorise": autorise})


@login_required
def nouveau(request):
    initial = {}
    if request.GET.get("destinataire", "").isdigit():
        initial["destinataire"] = int(request.GET["destinataire"])
    form = MessageForm(request.POST or None, expediteur=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        envoyer(request.user, form.cleaned_data["destinataire"], form.cleaned_data["contenu"], form.cleaned_data["sujet"])
        messages.success(request, "Message envoyé.")
        return redirect("messagerie:conversation", user_id=form.cleaned_data["destinataire"].pk)
    return render(request, "messagerie/nouveau.html", {"form": form})


# ------------------------------------------------------------------ notifications
CIBLES = {
    TypeNotification.NOUVEAU_MESSAGE: "messagerie:boite",
    TypeNotification.DEVOIR_RENDU: "formateur:corrections",
    TypeNotification.DEVOIR_NOTE: "evaluations:devoirs",
    TypeNotification.FORMATION_VALIDEE: "tableau_bord:formateur",
    TypeNotification.FORMATION_REFUSEE: "tableau_bord:formateur",
    TypeNotification.FORMATION_A_VALIDER: "gestion:formations",
    TypeNotification.CERTIFICAT_DISPONIBLE: "certificats:mes_certificats",
}


@login_required
def notifications(request):
    return render(request, "messagerie/notifications.html", {"notifications": request.user.notifications.all()[:100]})


@login_required
def ouvrir_notification(request, pk):
    notification = get_object_or_404(Notification, pk=pk, utilisateur=request.user)
    if not notification.lue:
        notification.lue = True
        notification.save(update_fields=["lue"])
    return redirect(reverse(CIBLES.get(notification.type, "messagerie:notifications")))


@login_required
@require_POST
def tout_lire(request):
    request.user.notifications.filter(lue=False).update(lue=True)
    return redirect("messagerie:notifications")
