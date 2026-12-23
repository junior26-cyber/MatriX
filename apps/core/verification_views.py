"""Vues PDF serveur, QR code SVG (CSP-safe) et vérification publique d'authenticité."""

from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django_ratelimit.decorators import ratelimit

from apps.caisse.models import Paiement
from apps.comptes.models import Profil
from apps.core.authenticity import (
    calculer_signature_document,
    formater_code_controle,
    masquer_nom_client,
    url_verification,
    verifier_signature_document,
)
from apps.core.pdf_documents import generer_pdf_facture, generer_pdf_recu
from apps.core.permissions import profils_requis
from apps.core.qr import generer_qr_svg
from apps.ventes.models import Facture
from apps.ventes.selectors import factures_visibles


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
@never_cache
def telecharger_facture_pdf(request, facture_id):
    """Télécharge le PDF officiel d'un document de vente avec QR code d'authenticité."""
    facture = get_object_or_404(
        factures_visibles(request.user).select_related("client", "createur").prefetch_related("lignes"),
        pk=facture_id,
    )
    signature = calculer_signature_document("facture", facture)
    verif_url = url_verification(request, "facture", facture)
    pdf_bytes = generer_pdf_facture(facture, verification_url=verif_url, signature=signature)
    filename = f"matrix-{facture.numero or 'brouillon'}.pdf"
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@profils_requis(Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
@never_cache
def telecharger_recu_pdf(request, paiement_id):
    """Télécharge le PDF officiel d'un reçu de paiement avec QR code d'authenticité."""
    paiement = get_object_or_404(
        Paiement.objects.select_related("facture__client", "caissier"),
        pk=paiement_id,
    )
    signature = calculer_signature_document("recu", paiement)
    verif_url = url_verification(request, "recu", paiement)
    pdf_bytes = generer_pdf_recu(paiement, verification_url=verif_url, signature=signature)
    filename = f"matrix-{paiement.numero_recu}.pdf"
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
@never_cache
def qr_code_document_svg(request, type_doc, doc_id):
    """Sert le QR code SVG d'un document autorisé (100 % compatible CSP img-src 'self')."""
    if type_doc == "facture":
        objet = get_object_or_404(factures_visibles(request.user), pk=doc_id)
    elif type_doc == "recu":
        if request.user.profil not in {Profil.CAISSE, Profil.RESPONSABLE} and not request.user.is_superuser:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        objet = get_object_or_404(Paiement.objects.select_related("facture"), pk=doc_id)
    else:
        raise Http404
    verif_url = url_verification(request, type_doc, objet)
    svg = generer_qr_svg(verif_url)
    response = HttpResponse(svg, content_type="image/svg+xml; charset=utf-8")
    response["X-Content-Type-Options"] = "nosniff"
    return response


@ratelimit(key="ip", rate="30/m", method="GET", block=True)
@require_GET
@never_cache
def verifier_document(request, type_doc, doc_id):
    """Page publique anti-fraude : confirme l'authenticité sans exposer le détail commercial."""
    sig = request.GET.get("sig", "")
    if type_doc == "facture":
        objet = get_object_or_404(Facture.objects.select_related("client"), pk=doc_id)
        valide = verifier_signature_document("facture", objet, sig)
        contexte = {
            "valide": valide,
            "type_label": objet.get_type_document_display(),
            "numero": objet.numero or "BROUILLON",
            "date_emission": objet.date_creation,
            "statut": objet.get_statut_display(),
            "montant": objet.total_net,
            "client_masque": masquer_nom_client(objet.client.nom),
            "code_controle": formater_code_controle(sig) if sig else "ABSENT",
            "type_doc": "facture",
        }
    elif type_doc == "recu":
        objet = get_object_or_404(Paiement.objects.select_related("facture__client"), pk=doc_id)
        valide = verifier_signature_document("recu", objet, sig)
        contexte = {
            "valide": valide,
            "type_label": "Reçu de paiement",
            "numero": objet.numero_recu,
            "reference_facture": objet.facture.numero or "—",
            "date_emission": objet.date_heure,
            "statut": "Paiement enregistré",
            "montant": objet.montant,
            "moyen": objet.get_moyen_display(),
            "client_masque": masquer_nom_client(objet.facture.client.nom),
            "code_controle": formater_code_controle(sig) if sig else "ABSENT",
            "type_doc": "recu",
        }
    else:
        raise Http404

    return render(
        request,
        "core/verifier_document.html",
        contexte,
        status=200 if valide else 400,
    )
