from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.shortcuts import redirect, render

from .forms import ContactForm


def contact(request):
    """Le message est envoyé par email à l'administration (non enregistré en base)."""
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        send_mail(f"[SkillUp contact] {d['sujet']}", f"De : {d['nom']} <{d['email']}>\n\n{d['message']}",
                  settings.DEFAULT_FROM_EMAIL, [settings.CONTACT_EMAIL], fail_silently=False)
        messages.success(request, "Votre message a bien été envoyé. Nous vous répondrons par email.")
        return redirect("pages:contact")
    return render(request, "pages/contact.html", {"form": form})


def a_propos(request):
    return render(request, "pages/a_propos.html")


def faq(request):
    return render(request, "pages/faq.html")
