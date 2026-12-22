"""Charge un jeu de démonstration fictif, répétable et réservé au développement."""

from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.approvisionnement.models import CommandeFournisseur, Fournisseur, StatutCommande
from apps.approvisionnement.services import (
    ajouter_ligne_commande,
    creer_commande,
    creer_reception,
    soumettre_commande,
)
from apps.caisse.services import encaisser
from apps.clients.models import Client, TypeClient
from apps.comptes.models import Profil, Utilisateur
from apps.stock.models import Categorie, Inventaire, Produit, StatutInventaire, Unite
from apps.stock.services import (
    creer_categorie,
    creer_inventaire,
    creer_produit,
    enregistrer_comptage,
    enregistrer_mouvement,
    identifier_ecarts,
)
from apps.validations.models import DemandeValidation, StatutDemande, TypeDemande
from apps.validations.services import creer_demande, decider_demande
from apps.ventes.models import Facture, StatutFacture, TypeDocument
from apps.ventes.services import ajouter_ligne, creer_document, soumettre_document


class Command(BaseCommand):
    help = "Ajoute des données fictives de démonstration à la base locale."

    categories = (
        "Ciment",
        "Fer à béton",
        "Carrelage",
        "Sable et gravier",
        "Tôles",
        "Peinture",
        "Plomberie",
        "Outillage",
    )
    produits_demo = (
        ("Ciment", "Ciment CPJ 35 — sac 50 kg", Unite.SAC, 5200),
        ("Ciment", "Ciment CPA 45 — sac 50 kg", Unite.SAC, 5900),
        ("Ciment", "Ciment blanc — sac 25 kg", Unite.SAC, 7800),
        ("Ciment", "Chaux hydraulique — sac 25 kg", Unite.SAC, 4500),
        ("Fer à béton", "Fer à béton HA 6 mm — 12 m", Unite.BARRE, 2900),
        ("Fer à béton", "Fer à béton HA 8 mm — 12 m", Unite.BARRE, 4700),
        ("Fer à béton", "Fer à béton HA 10 mm — 12 m", Unite.BARRE, 7200),
        ("Fer à béton", "Fer à béton HA 12 mm — 12 m", Unite.BARRE, 10400),
        ("Fer à béton", "Fer à béton HA 14 mm — 12 m", Unite.BARRE, 14200),
        ("Fer à béton", "Fer à béton HA 16 mm — 12 m", Unite.BARRE, 18500),
        ("Carrelage", "Carrelage grès beige 40×40", Unite.M2, 6500),
        ("Carrelage", "Carrelage grès gris 60×60", Unite.M2, 9800),
        ("Carrelage", "Faïence blanche 25×40", Unite.M2, 7100),
        ("Carrelage", "Carrelage extérieur antidérapant", Unite.M2, 8500),
        ("Sable et gravier", "Sable fin lavé", Unite.M3, 18000),
        ("Sable et gravier", "Sable de construction", Unite.M3, 14500),
        ("Sable et gravier", "Gravier 5/15", Unite.M3, 22500),
        ("Sable et gravier", "Gravier 15/25", Unite.M3, 24000),
        ("Sable et gravier", "Moellons de carrière", Unite.M3, 19500),
        ("Tôles", "Tôle bac acier galvanisée 3 m", Unite.PIECE, 6200),
        ("Tôles", "Tôle bac acier prélaquée 3 m", Unite.PIECE, 8500),
        ("Tôles", "Tôle ondulée galvanisée 2 m", Unite.PIECE, 4300),
        ("Tôles", "Tôle plate galvanisée 1×2 m", Unite.PIECE, 12500),
        ("Peinture", "Peinture acrylique blanche 20 L", Unite.LITRE, 950),
        ("Peinture", "Peinture acrylique ivoire 20 L", Unite.LITRE, 1100),
        ("Peinture", "Peinture antirouille rouge 1 L", Unite.LITRE, 3200),
        ("Plomberie", "Tuyau PVC évacuation Ø 100 mm — 4 m", Unite.PIECE, 5400),
        ("Plomberie", "Tuyau PVC pression Ø 25 mm — 6 m", Unite.PIECE, 2600),
        ("Plomberie", "Coude PVC Ø 100 mm", Unite.PIECE, 850),
        ("Plomberie", "Robinet laiton 1/2 pouce", Unite.PIECE, 3800),
        ("Outillage", "Pelle ronde manche bois", Unite.PIECE, 6500),
        ("Outillage", "Brouette de chantier", Unite.PIECE, 42000),
    )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo est désactivé hors du mode DEBUG.")

        vente, stock, caisse, responsable = self._utilisateurs_existants()

        categories = self._categories(stock)
        produits = self._produits(categories, stock)
        clients = self._clients()
        fournisseurs = self._fournisseurs()
        self._documents(vente, caisse, responsable, clients, produits)
        self._approvisionnement(stock, responsable, fournisseurs[0], produits[4])
        self._inventaire(stock, produits)
        self._resume()

    def _utilisateurs_existants(self):
        utilisateurs = Utilisateur.objects.filter(is_active=True).order_by("identifiant")
        vente = utilisateurs.filter(profil=Profil.VENTE).first()
        responsables = list(utilisateurs.filter(profil=Profil.RESPONSABLE)[:2])
        if vente is None or not responsables:
            raise CommandError(
                "Il faut au moins un compte Vente et un compte Responsable déjà présents. "
                "La commande ne crée ni ne modifie aucun compte."
            )
        responsable = responsables[0]
        stock = utilisateurs.filter(profil=Profil.STOCK).first()
        caisse = utilisateurs.filter(profil=Profil.CAISSE).first()
        if stock is None:
            stock = responsables[1] if len(responsables) > 1 else vente
        if caisse is None:
            caisse = responsable
        return vente, stock, caisse, responsable

    def _categories(self, utilisateur):
        categories = {}
        for libelle in self.categories:
            categorie = Categorie.objects.filter(libelle=f"DÉMO — {libelle}").first()
            if categorie is None:
                categorie = creer_categorie(f"DÉMO — {libelle}", utilisateur)
            categories[libelle] = categorie
        return categories

    def _produits(self, categories, utilisateur):
        produits = []
        for index, (nom_categorie, designation, unite, prix) in enumerate(self.produits_demo):
            produit = Produit.objects.filter(designation=designation).first()
            if produit is None:
                produit = creer_produit(
                    utilisateur=utilisateur,
                    designation=designation,
                    categorie=categories[nom_categorie],
                    unite=unite,
                    prix_unitaire=prix,
                    seuil_alerte=Decimal(5),
                    actif=True,
                )
                enregistrer_mouvement(
                    produit_id=produit.pk,
                    type_mouvement="ENTREE",
                    quantite=Decimal(12 + index % 9),
                    motif="Stock initial fictif — seed_demo",
                    utilisateur=utilisateur,
                    reference_type="DEMO",
                    reference_id=designation[:64],
                )
            produits.append(produit)
        return produits

    def _clients(self):
        specs = (
            ("DÉMO — Ama Mensah", TypeClient.PARTICULIER, "90 00 00 01"),
            ("DÉMO — Ets Kossi BTP", TypeClient.APPEL_OFFRES, "90 00 00 02"),
            ("DÉMO — Komi Construction", TypeClient.PARTICULIER, "90 00 00 03"),
            ("DÉMO — Entreprise Agbo Frères", TypeClient.PARTICULIER, "90 00 00 04"),
            ("DÉMO — Commune de Zio", TypeClient.APPEL_OFFRES, "90 00 00 05"),
            ("DÉMO — Afi Bâtiment", TypeClient.PARTICULIER, "90 00 00 06"),
            ("DÉMO — Ets Togo Habitat", TypeClient.APPEL_OFFRES, "90 00 00 07"),
        )
        clients = {}
        for nom, type_client, telephone in specs:
            client = Client.objects.filter(nom=nom).first()
            if client is None:
                client = Client.objects.create(
                    nom=nom,
                    type_client=type_client,
                    telephone=telephone,
                    adresse="Adresse fictive — Togo",
                )
            clients[nom] = client
        return clients

    def _fournisseurs(self):
        noms = (
            "DÉMO — Cimenterie du Golfe",
            "DÉMO — Métaux et Profilés SA",
            "DÉMO — Carrelages du Togo",
            "DÉMO — Carrière de Tsévié",
            "DÉMO — Quincaillerie Centrale",
        )
        fournisseurs = []
        for index, nom in enumerate(noms, start=1):
            fournisseur, _ = Fournisseur.objects.get_or_create(
                nom=nom,
                defaults={
                    "telephone": f"22 00 00 {index:02d}",
                    "email": f"fournisseur{index}@exemple.invalid",
                    "adresse": "Adresse fictive — Togo",
                },
            )
            fournisseurs.append(fournisseur)
        return fournisseurs

    def _documents(self, vente, caisse, responsable, clients, produits):
        for type_document, client_key, produit, quantite in (
            (TypeDocument.DEVIS, "DÉMO — Ama Mensah", produits[0], Decimal(2)),
            (TypeDocument.PRO_FORMA, "DÉMO — Komi Construction", produits[10], Decimal(8)),
        ):
            client = clients[client_key]
            facture = Facture.objects.filter(
                createur=vente, client=client, type_document=type_document
            ).first()
            if facture is None:
                facture = creer_document(client=client, utilisateur=vente, type_document=type_document)
                ajouter_ligne(
                    facture_id=facture.pk, produit_id=produit.pk, quantite=quantite, utilisateur=vente
                )
                soumettre_document(facture_id=facture.pk, utilisateur=vente)

        samples = (
            ("DÉMO — Komi Construction", produits[1], Decimal(2), "BROUILLON"),
            ("DÉMO — Afi Bâtiment", produits[2], Decimal(3), "EN_ATTENTE_VALIDATION"),
            ("DÉMO — Entreprise Agbo Frères", produits[3], Decimal(4), "REJETEE"),
            ("DÉMO — Togo Habitat", produits[4], Decimal(5), "VALIDEE"),
            ("DÉMO — Ama Mensah", produits[5], Decimal(2), "PAYEE"),
            ("DÉMO — Ets Kossi BTP", produits[6], Decimal(3), "A_CREDIT"),
        )
        # Align the key with the exact label stored in the demo client set.
        samples = tuple(
            (
                "DÉMO — Ets Togo Habitat" if client_key == "DÉMO — Togo Habitat" else client_key,
                produit,
                quantite,
                statut,
            )
            for client_key, produit, quantite, statut in samples
        )
        for client_key, produit, quantite, statut in samples:
            client = clients[client_key]
            facture = Facture.objects.filter(
                createur=vente, client=client, type_document=TypeDocument.FACTURE
            ).first()
            if facture is None:
                facture = creer_document(client=client, utilisateur=vente, type_document=TypeDocument.FACTURE)
                ajouter_ligne(
                    facture_id=facture.pk, produit_id=produit.pk, quantite=quantite, utilisateur=vente
                )
            if facture.statut == StatutFacture.BROUILLON and statut != "BROUILLON":
                soumettre_document(
                    facture_id=facture.pk,
                    utilisateur=vente,
                    demander_credit=statut == "A_CREDIT",
                )
            if facture.statut == StatutFacture.EN_ATTENTE_VALIDATION and statut not in {
                "BROUILLON",
                "EN_ATTENTE_VALIDATION",
            }:
                demande = DemandeValidation.objects.filter(
                    type_demande=TypeDemande.FACTURE,
                    objet_id=str(facture.pk),
                    statut=StatutDemande.EN_ATTENTE,
                ).first()
                if demande:
                    decider_demande(
                        demande_id=demande.pk,
                        decideur=responsable,
                        accepter=statut != "REJETEE",
                        motif="Document fictif rejeté pour la démonstration." if statut == "REJETEE" else "",
                    )
            facture.refresh_from_db()
            if statut == "PAYEE" and facture.statut == StatutFacture.VALIDEE:
                encaisser(
                    facture_id=facture.pk,
                    montant=facture.total_net,
                    moyen="ESPECES",
                    caissier=caisse,
                    cle_idempotence=uuid5(NAMESPACE_URL, f"matrix-seed-demo:{facture.pk}"),
                )

    def _approvisionnement(self, stock, responsable, fournisseur, produit):
        commande_attente = CommandeFournisseur.objects.filter(
            createur=stock, fournisseur=fournisseur, statut=StatutCommande.EN_ATTENTE_VALIDATION
        ).first()
        if commande_attente is None:
            commande_attente = creer_commande(fournisseur=fournisseur, utilisateur=stock)
            ajouter_ligne_commande(
                commande_id=commande_attente.pk, produit=produit, quantite=Decimal(20), prix_unitaire=4600
            )
            soumettre_commande(commande_id=commande_attente.pk, utilisateur=stock)

        commande_validee = CommandeFournisseur.objects.filter(
            createur=stock, fournisseur=fournisseur, statut=StatutCommande.VALIDEE
        ).first()
        if commande_validee is None:
            commande_validee = creer_commande(fournisseur=fournisseur, utilisateur=stock)
            ligne = ajouter_ligne_commande(
                commande_id=commande_validee.pk, produit=produit, quantite=Decimal(30), prix_unitaire=4550
            )
            soumettre_commande(commande_id=commande_validee.pk, utilisateur=stock)
            commande_validee.refresh_from_db()
            if commande_validee.statut == StatutCommande.EN_ATTENTE_VALIDATION:
                demande = DemandeValidation.objects.filter(
                    type_demande=TypeDemande.COMMANDE,
                    objet_id=str(commande_validee.pk),
                    statut=StatutDemande.EN_ATTENTE,
                ).first()
                if demande:
                    decider_demande(demande_id=demande.pk, decideur=responsable, accepter=True)
            ligne.refresh_from_db()
        if not commande_validee.receptions.exists():
            ligne = commande_validee.lignes.first()
            creer_reception(
                commande_id=commande_validee.pk,
                quantites={str(ligne.pk): Decimal(10)},
                utilisateur=stock,
                motif_ecart="Réception partielle fictive de démonstration.",
            )

    def _inventaire(self, stock, produits):
        inventaire = Inventaire.objects.filter(
            createur=stock, statut=StatutInventaire.ECARTS_IDENTIFIES
        ).first()
        if inventaire:
            return
        if Inventaire.objects.filter(createur=stock, statut=StatutInventaire.VALIDE).exists():
            return
        inventaire = creer_inventaire(utilisateur=stock)
        for ligne in inventaire.lignes.select_related("produit"):
            ecart = Decimal(1) if ligne.produit_id == produits[0].pk else Decimal(0)
            enregistrer_comptage(
                inventaire_id=inventaire.pk,
                produit_id=ligne.produit_id,
                quantite_comptee=ligne.quantite_theorique + ecart,
                utilisateur=stock,
            )
        identifier_ecarts(inventaire_id=inventaire.pk, utilisateur=stock)
        creer_demande(type_demande=TypeDemande.INVENTAIRE, objet_id=inventaire.pk, demandeur=stock)

    def _resume(self):
        self.stdout.write(self.style.SUCCESS("Données de démonstration présentes dans la base."))
        self.stdout.write(
            "32 produits, 8 catégories, 7 clients et 5 fournisseurs; documents et workflows exemples."
        )
        self.stdout.write(
            "Les comptes existants ont été réutilisés uniquement comme auteurs; aucun compte n'a été créé ou modifié."
        )
