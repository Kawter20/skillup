from io import BytesIO

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from comptes.models import Role
from comptes.permissions import role_requis

from .models import Certificat

ENCRE, JAUNE, VIOLET = colors.HexColor("#111827"), colors.HexColor("#FDE047"), colors.HexColor("#A78BFA")


@role_requis(Role.APPRENANT)
def mes_certificats(request):
    certificats = Certificat.objects.filter(inscription__apprenant=request.user).select_related("inscription__formation").order_by("-date_emission")
    en_cours = request.user.inscriptions.filter(statut="EN_COURS").select_related("formation")
    return render(request, "certificats/mes_certificats.html", {"certificats": certificats, "en_cours": en_cours})


def _pdf(certificat):
    tampon = BytesIO()
    largeur, hauteur = landscape(A4)
    c = canvas.Canvas(tampon, pagesize=landscape(A4))
    c.setTitle(f"Certificat {certificat.code_verification}")
    c.setFillColor(JAUNE); c.rect(0, 0, largeur, hauteur, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setStrokeColor(ENCRE); c.setLineWidth(4)
    c.rect(30, 30, largeur - 60, hauteur - 60, fill=1, stroke=1)
    c.setStrokeColor(VIOLET); c.setLineWidth(2); c.rect(44, 44, largeur - 88, hauteur - 88, fill=0, stroke=1)
    c.setFillColor(ENCRE)
    c.setFont("Helvetica-Bold", 22); c.drawCentredString(largeur / 2, hauteur - 100, "SkillUp")
    c.setFont("Helvetica-Bold", 38); c.drawCentredString(largeur / 2, hauteur - 170, "CERTIFICAT DE RÉUSSITE")
    c.setFont("Helvetica", 16); c.drawCentredString(largeur / 2, hauteur - 225, "Il est certifié que")
    c.setFont("Helvetica-Bold", 32); c.drawCentredString(largeur / 2, hauteur - 275, certificat.inscription.apprenant.nom_complet)
    c.setFont("Helvetica", 16); c.drawCentredString(largeur / 2, hauteur - 320, "a suivi avec succès la formation")
    c.setFont("Helvetica-Bold", 24); c.drawCentredString(largeur / 2, hauteur - 360, certificat.inscription.formation.titre)
    c.setFont("Helvetica", 13)
    c.drawCentredString(largeur / 2, 110, f"Délivré le {timezone.localtime(certificat.date_emission).strftime('%d/%m/%Y')}")
    c.drawCentredString(largeur / 2, 85, f"Code de vérification : {certificat.code_verification}")
    c.setFont("Helvetica", 10); c.drawCentredString(largeur / 2, 62, "Vérifiez ce certificat sur la page « Vérifier un certificat » du site SkillUp.")
    c.showPage(); c.save()
    return tampon.getvalue()


@role_requis(Role.APPRENANT, Role.ADMINISTRATEUR)
def telecharger(request, pk):
    certificat = get_object_or_404(Certificat.objects.select_related("inscription__apprenant", "inscription__formation"), pk=pk)
    if request.user.role == Role.APPRENANT and certificat.inscription.apprenant_id != request.user.id:
        raise Http404
    reponse = HttpResponse(_pdf(certificat), content_type="application/pdf")
    reponse["Content-Disposition"] = f'attachment; filename="certificat-{certificat.code_verification}.pdf"'
    return reponse


def verifier(request):
    """Page publique : vérifie un certificat grâce à son code."""
    code = (request.GET.get("code") or "").strip()
    certificat = None
    if code:
        certificat = Certificat.objects.select_related("inscription__apprenant", "inscription__formation").filter(code_verification__iexact=code).first()
    return render(request, "certificats/verifier.html", {"code": code, "certificat": certificat, "recherche": bool(code)})
