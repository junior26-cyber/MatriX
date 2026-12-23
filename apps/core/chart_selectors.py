from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.approvisionnement.models import CommandeFournisseur
from apps.caisse.models import MouvementCaisse, MoyenPaiement, Paiement
from apps.clients.models import TypeClient
from apps.comptes.models import Profil
from apps.journal.models import JournalAudit
from apps.stock.models import Inventaire, MouvementStock, Produit
from apps.ventes.models import Facture, LigneFacture, StatutFacture, TypeDocument

STATUTS_VENTE = [StatutFacture.PAYEE, StatutFacture.A_CREDIT, StatutFacture.SOLDEE]
CASH_MIN_FLOAT = 200_000


def _decimal(value):
    return float(value or Decimal(0))


def _chart(identifiant, titre, labels, values, *, unit="count", kind="bar", **extra):
    payload = {
        "id": identifiant,
        "titre": titre,
        "labels": labels,
        "valeurs": [_decimal(value) for value in values],
        "format": unit,
        "type": kind,
    }
    payload.update(extra)
    return payload


def _factures(utilisateur, debut, fin):
    qs = Facture.objects.filter(
        type_document=TypeDocument.FACTURE,
        statut__in=STATUTS_VENTE,
        date_creation__date__gte=debut,
        date_creation__date__lte=fin,
    )
    if utilisateur.profil == Profil.VENTE:
        qs = qs.filter(createur=utilisateur)
    return qs


def _ventes_temps(utilisateur, debut, fin):
    rows = (
        _factures(utilisateur, debut, fin)
        .annotate(jour=TruncDate("date_creation"))
        .values("jour")
        .annotate(total=Sum("total_net"))
        .order_by("jour")
    )
    return _chart(
        "ventes-temps",
        "Chiffre d’affaires dans le temps",
        [row["jour"].isoformat() for row in rows],
        [row["total"] for row in rows],
        unit="montant",
        kind="line",
    )


def _produits_vendus(utilisateur, debut, fin):
    lignes = LigneFacture.objects.filter(facture__in=_factures(utilisateur, debut, fin))
    rows = lignes.values("designation").annotate(quantite=Sum("quantite")).order_by("-quantite")[:10]
    return _chart(
        "produits-vendus",
        "Top produits vendus",
        [row["designation"] for row in rows],
        [row["quantite"] for row in rows],
        unit="quantite",
        kind="bar",
        orientation="horizontal",
    )


def _statuts_factures(utilisateur, debut, fin):
    qs = Facture.objects.filter(
        type_document=TypeDocument.FACTURE,
        date_creation__date__gte=debut,
        date_creation__date__lte=fin,
    )
    if utilisateur.profil == Profil.VENTE:
        qs = qs.filter(createur=utilisateur)
    rows = qs.values("statut").annotate(nombre=Count("id")).order_by("statut")
    return _chart(
        "statuts-factures",
        "Factures par statut",
        [row["statut"].replace("_", " ").title() for row in rows],
        [row["nombre"] for row in rows],
        kind="doughnut",
    )


def _validation_vente(utilisateur, debut, fin):
    qs = Facture.objects.filter(
        type_document=TypeDocument.FACTURE,
        date_creation__date__gte=debut,
        date_creation__date__lte=fin,
    )
    if utilisateur.profil == Profil.VENTE:
        qs = qs.filter(createur=utilisateur)
    accepted = qs.filter(statut__in=STATUTS_VENTE).count()
    rejected = qs.filter(statut=StatutFacture.REJETEE).count()
    return _chart("validation-vente", "Validation et rejet", ["Validées", "Rejetées"], [accepted, rejected])


def _stock_categorie():
    rows = (
        Produit.objects.filter(actif=True)
        .values("categorie__libelle")
        .annotate(quantite=Sum("quantite_stock"))
        .order_by("-quantite")[:12]
    )
    return _chart(
        "stock-categorie",
        "Niveau de stock par catégorie",
        [row["categorie__libelle"] for row in rows],
        [row["quantite"] for row in rows],
        unit="quantite",
    )


def _stock_alertes():
    rows = list(
        Produit.objects.filter(actif=True, quantite_stock__lte=F("seuil_alerte"))
        .order_by("quantite_stock", "designation")[:10]
        .values("designation", "quantite_stock", "seuil_alerte")
    )
    valeurs = [_decimal(row["quantite_stock"]) for row in rows]
    seuils = [_decimal(row["seuil_alerte"]) for row in rows]
    return _chart(
        "stock-alertes",
        "Produits sous le seuil d’alerte",
        [row["designation"] for row in rows],
        valeurs,
        unit="quantite",
        seuils=seuils,
        series={"Stock actuel": valeurs, "Seuil minimum": seuils},
    )


def _sante_stock():
    rows = list(
        Produit.objects.filter(actif=True)
        .annotate(marge=F("quantite_stock") - F("seuil_alerte"))
        .order_by("marge", "designation")[:10]
        .values("designation", "quantite_stock", "seuil_alerte")
    )
    valeurs = [_decimal(row["quantite_stock"]) for row in rows]
    seuils = [_decimal(row["seuil_alerte"]) for row in rows]
    return _chart(
        "sante-stock",
        "Santé du stock vs seuil minimum",
        [row["designation"] for row in rows],
        valeurs,
        unit="quantite",
        seuils=seuils,
        series={"Stock actuel": valeurs, "Seuil minimum": seuils},
    )


def _mouvements_temps(debut, fin):
    rows = (
        MouvementStock.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
        .annotate(jour=TruncDate("date_heure"))
        .values("jour", "type_mouvement")
        .annotate(quantite=Sum("quantite"))
        .order_by("jour")
    )
    dates = sorted({row["jour"].isoformat() for row in rows})
    result = _chart(
        "mouvements-temps",
        "Entrées et sorties dans le temps",
        dates,
        [0] * len(dates),
        unit="quantite",
        kind="line",
    )
    result["series"] = {
        name: [
            _decimal(
                next(
                    (
                        row["quantite"]
                        for row in rows
                        if row["jour"].isoformat() == label and row["type_mouvement"] == code
                    ),
                    0,
                )
            )
            for label in dates
        ]
        for code, name in [("ENTREE", "Entrées"), ("SORTIE", "Sorties")]
    }
    result["valeurs"] = [
        sum(result["series"][name][index] for name in result["series"]) for index in range(len(dates))
    ]
    return result


def _commandes_statut():
    rows = CommandeFournisseur.objects.values("statut").annotate(nombre=Count("id")).order_by("statut")
    return _chart(
        "commandes-statut",
        "Commandes par statut",
        [row["statut"].replace("_", " ").title() for row in rows],
        [row["nombre"] for row in rows],
    )


def _paiements_moyen(debut, fin):
    paiements = Paiement.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
    rows = [
        (label, paiements.filter(moyen=code).aggregate(total=Sum("montant"))["total"] or Decimal(0))
        for code, label in MoyenPaiement.choices
    ]
    total_encaisse = sum((row[1] for row in rows), Decimal(0))
    return _chart(
        "paiements-moyen",
        "Répartition caisse par moyen de paiement",
        [row[0] for row in rows],
        [row[1] for row in rows],
        unit="montant",
        kind="doughnut",
        seuil_caisse=CASH_MIN_FLOAT,
        kpi_total=_decimal(total_encaisse),
    )


def _ca_vs_creances(debut, fin):
    ca_rows = (
        Paiement.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
        .annotate(jour=TruncDate("date_heure"))
        .values("jour")
        .annotate(total=Sum("montant"))
        .order_by("jour")
    )
    creance_rows = (
        Facture.objects.filter(
            type_document=TypeDocument.FACTURE,
            statut=StatutFacture.A_CREDIT,
            client__type_client=TypeClient.APPEL_OFFRES,
            date_creation__date__gte=debut,
            date_creation__date__lte=fin,
        )
        .annotate(jour=TruncDate("date_creation"))
        .values("jour")
        .annotate(total=Sum("montant_restant_du"))
        .order_by("jour")
    )
    dates = sorted({row["jour"].isoformat() for row in ca_rows} | {row["jour"].isoformat() for row in creance_rows})
    ca_map = {row["jour"].isoformat(): _decimal(row["total"]) for row in ca_rows}
    creance_map = {row["jour"].isoformat(): _decimal(row["total"]) for row in creance_rows}
    ca_values = [ca_map.get(label, 0.0) for label in dates]
    creance_values = [creance_map.get(label, 0.0) for label in dates]
    return _chart(
        "ca-vs-creances",
        "CA encaissé vs Créances (Appels d’offres)",
        dates,
        ca_values,
        unit="montant",
        kind="mixed",
        series_mixed={
            "bar": {"label": "CA encaissé", "data": ca_values},
            "line": {"label": "Créances restant dû (AO)", "data": creance_values},
        },
        series={
            "CA encaissé": ca_values,
            "Créances restant dû (AO)": creance_values,
        },
    )


def _factures_a_encaisser(debut, fin):
    rows = (
        Facture.objects.filter(
            type_document=TypeDocument.FACTURE,
            statut__in=[StatutFacture.VALIDEE, StatutFacture.A_CREDIT],
            date_creation__date__gte=debut,
            date_creation__date__lte=fin,
        )
        .values("statut")
        .annotate(nombre=Count("id"))
        .order_by("statut")
    )
    return _chart(
        "factures-a-encaisser",
        "Factures en attente d’encaissement",
        [row["statut"].replace("_", " ").title() for row in rows],
        [row["nombre"] for row in rows],
    )


def _finance_temps(debut, fin):
    paiements = (
        Paiement.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
        .annotate(jour=TruncDate("date_heure"))
        .values("jour")
        .annotate(total=Sum("montant"))
        .order_by("jour")
    )
    depenses = (
        MouvementCaisse.objects.filter(
            type_mouvement=MouvementCaisse.Type.DEPENSE,
            date_heure__date__gte=debut,
            date_heure__date__lte=fin,
        )
        .annotate(jour=TruncDate("date_heure"))
        .values("jour")
        .annotate(total=Sum("montant"))
    )
    dates = sorted(
        {row["jour"].isoformat() for row in paiements} | {row["jour"].isoformat() for row in depenses}
    )
    result = _chart(
        "recettes-depenses", "Recettes contre dépenses", dates, [0] * len(dates), unit="montant", kind="line"
    )
    result["series"] = {
        "Recettes": [
            _decimal(next((row["total"] for row in paiements if row["jour"].isoformat() == label), 0))
            for label in dates
        ],
        "Dépenses": [
            _decimal(next((row["total"] for row in depenses if row["jour"].isoformat() == label), 0))
            for label in dates
        ],
    }
    result["valeurs"] = [
        sum(result["series"][name][index] for name in result["series"]) for index in range(len(dates))
    ]
    return result


def _vendeurs(debut, fin):
    rows = (
        _factures_responsable(debut, fin)
        .values("createur__nom_complet")
        .annotate(total=Sum("total_net"))
        .order_by("-total")[:10]
    )
    return _chart(
        "ventes-vendeur",
        "Ventes par vendeur",
        [row["createur__nom_complet"] for row in rows],
        [row["total"] for row in rows],
        unit="montant",
    )


def _factures_responsable(debut, fin):
    return Facture.objects.filter(
        type_document=TypeDocument.FACTURE,
        statut__in=STATUTS_VENTE,
        date_creation__date__gte=debut,
        date_creation__date__lte=fin,
    )


def _creances_agees():
    today = timezone.localdate()
    qs = Facture.objects.filter(statut=StatutFacture.A_CREDIT)
    groups = [
        ("0–30 jours", today - timedelta(days=30), today),
        ("31–60 jours", today - timedelta(days=60), today - timedelta(days=31)),
        ("61 jours et +", None, today - timedelta(days=61)),
    ]
    values = []
    for _, start, end in groups:
        lines = qs.filter(date_creation__date__lte=end)
        if start:
            lines = lines.filter(date_creation__date__gte=start)
        values.append(lines.aggregate(total=Sum("montant_restant_du"))["total"] or Decimal(0))
    return _chart(
        "creances-age", "Créances et ancienneté", [row[0] for row in groups], values, unit="montant"
    )


def _activite_service(debut, fin):
    rows = (
        JournalAudit.objects.filter(date_heure__date__gte=debut, date_heure__date__lte=fin)
        .values("type_objet")
        .annotate(nombre=Count("id"))
        .order_by("-nombre")[:8]
    )
    return _chart(
        "activite-service",
        "Activité par service",
        [row["type_objet"] or "Autre" for row in rows],
        [row["nombre"] for row in rows],
    )


def _inventaires():
    rows = Inventaire.objects.values("statut").annotate(nombre=Count("id")).order_by("statut")
    return _chart(
        "ecarts-inventaire",
        "État des inventaires",
        [row["statut"].replace("_", " ").title() for row in rows],
        [row["nombre"] for row in rows],
    )


def graphiques_tableau_de_bord(utilisateur, debut, fin):
    profil = utilisateur.profil
    if profil == Profil.VENTE:
        return [
            _ventes_temps(utilisateur, debut, fin),
            _statuts_factures(utilisateur, debut, fin),
            _produits_vendus(utilisateur, debut, fin),
            _validation_vente(utilisateur, debut, fin),
        ]
    if profil == Profil.STOCK:
        return [
            _sante_stock(),
            _stock_alertes(),
            _stock_categorie(),
            _mouvements_temps(debut, fin),
            _commandes_statut(),
        ]
    if profil == Profil.CAISSE:
        return [_paiements_moyen(debut, fin), _finance_temps(debut, fin), _factures_a_encaisser(debut, fin)]
    if profil == Profil.RESPONSABLE:
        return [
            _ca_vs_creances(debut, fin),
            _produits_vendus(utilisateur, debut, fin),
            _paiements_moyen(debut, fin),
            _sante_stock(),
            _ventes_temps(utilisateur, debut, fin),
            _vendeurs(debut, fin),
            _creances_agees(),
            _statuts_factures(utilisateur, debut, fin),
            _inventaires(),
            _activite_service(debut, fin),
            _finance_temps(debut, fin),
        ]
    return []
