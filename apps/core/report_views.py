import csv

from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from apps.comptes.models import Profil
from apps.core.permissions import permission_autorisee, profils_requis

from .forms import PeriodeRapportForm
from .reporting import rapport_caisse, rapport_stock, rapport_ventes


def _donnees_graphique(type_rapport, donnees):
    if type_rapport == "ventes":
        lignes = list(donnees["produits"])
        return {
            "titre": "Chiffre d’affaires par produit",
            "labels": [ligne["designation"] for ligne in lignes],
            "valeurs": [float(ligne["montant"]) for ligne in lignes],
            "format": "montant",
            "type": "bar",
            "orientation": "horizontal",
        }
    if type_rapport == "stock":
        lignes = list(donnees["par_type"])
        return {
            "titre": "Volume des mouvements par type",
            "labels": [ligne["type_mouvement"].replace("_", " ").title() for ligne in lignes],
            "valeurs": [float(ligne["nombre"]) for ligne in lignes],
            "format": "quantite",
            "type": "bar",
        }
    lignes = donnees["par_moyen"]
    return {
        "titre": "Encaissements par moyen de paiement",
        "labels": [ligne["moyen"] for ligne in lignes],
        "valeurs": [float(ligne["total"]) for ligne in lignes],
        "format": "montant",
        "type": "doughnut",
        "seuil_caisse": 200_000,
    }


def _periode(request):
    today = timezone.localdate()
    form = PeriodeRapportForm(request.GET or None)
    if form.is_valid():
        debut = form.cleaned_data.get("debut") or today.replace(day=1)
        fin = form.cleaned_data.get("fin") or today
        if debut > fin:
            form.add_error("fin", "La date de fin doit suivre la date de début.")
            return form, today.replace(day=1), today
        return form, debut, fin
    return form, today.replace(day=1), today


def _rapport(request, type_rapport):
    droit = (
        "ventes_propres" if type_rapport == "ventes" and request.user.profil == Profil.VENTE else type_rapport
    )
    if not permission_autorisee(request.user.profil, "rapports", droit):
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied
    form, debut, fin = _periode(request)
    donnees = (
        {"ventes": rapport_ventes, "stock": rapport_stock, "caisse": rapport_caisse}[type_rapport](
            request.user, debut, fin
        )
        if type_rapport == "ventes"
        else {"stock": rapport_stock, "caisse": rapport_caisse}[type_rapport](debut, fin)
    )
    return form, debut, fin, donnees


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
def rapport(request, type_rapport):
    form, debut, fin, donnees = _rapport(request, type_rapport)
    for cle in ("factures", "produits", "mouvements", "paiements", "mouvements_depenses"):
        if cle in donnees:
            donnees[f"{cle}_page"] = Paginator(donnees[cle], 25).get_page(request.GET.get("page"))
    graphique = _donnees_graphique(type_rapport, donnees)
    graphique.update(debut=debut.isoformat(), fin=fin.isoformat())
    return render(
        request,
        "core/rapport.html",
        {
            "type_rapport": type_rapport,
            "form": form,
            "debut": debut,
            "fin": fin,
            "donnees": donnees,
            "graphique": graphique,
        },
    )


@profils_requis(Profil.VENTE, Profil.STOCK, Profil.CAISSE, Profil.RESPONSABLE)
@require_GET
def export_rapport_csv(request, type_rapport):
    _, debut, fin, donnees = _rapport(request, type_rapport)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="matrix-{type_rapport}-{debut}-{fin}.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)

    def safe(value):
        value = str(value if value is not None else "")
        return f"'{value}" if value.startswith(("=", "+", "-", "@")) else value

    if type_rapport == "ventes":
        writer.writerow(["Numero", "Date", "Client", "Type", "Statut", "Total FCFA", "Vendeur"])
        for facture in donnees["factures"]:
            writer.writerow(
                [
                    safe(facture.numero or "Brouillon"),
                    safe(facture.date_creation),
                    safe(facture.client.nom),
                    safe(facture.get_type_document_display()),
                    safe(facture.get_statut_display()),
                    safe(facture.total_net),
                    safe(facture.createur.nom_complet),
                ]
            )
    elif type_rapport == "stock":
        writer.writerow(
            ["Produit", "Categorie", "Unite", "Quantite", "Prix unitaire FCFA", "Valorisation FCFA"]
        )
        for produit in donnees["produits"]:
            writer.writerow(
                [
                    safe(produit.designation),
                    safe(produit.categorie.libelle),
                    safe(produit.get_unite_display()),
                    safe(produit.quantite_stock),
                    safe(produit.prix_unitaire),
                    safe(produit.quantite_stock * produit.prix_unitaire),
                ]
            )
    else:
        writer.writerow(["Recu", "Date", "Facture", "Montant FCFA", "Moyen", "Caissier"])
        for paiement in donnees["paiements"]:
            writer.writerow(
                [
                    safe(paiement.numero_recu),
                    safe(paiement.date_heure),
                    safe(paiement.facture.numero),
                    safe(paiement.montant),
                    safe(paiement.get_moyen_display()),
                    safe(paiement.caissier.nom_complet),
                ]
            )
        writer.writerow([])
        writer.writerow(["Depense", "Date", "Motif", "Montant FCFA"])
        for mouvement in donnees["mouvements_depenses"]:
            writer.writerow(
                ["DEPENSE", safe(mouvement.date_heure), safe(mouvement.motif), safe(mouvement.montant)]
            )
    return response
