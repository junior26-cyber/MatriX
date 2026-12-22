from decimal import Decimal
from uuid import uuid4

from django.test import Client, TestCase
from django.urls import reverse

from apps.approvisionnement.models import Fournisseur, StatutCommande
from apps.approvisionnement.services import (
    ajouter_ligne_commande,
    creer_commande,
    creer_reception,
    soumettre_commande,
)
from apps.caisse.models import Paiement
from apps.caisse.services import ErreurCaisse, arreter_caisse, encaisser
from apps.clients.models import Client as ClientModele
from apps.clients.models import TypeClient
from apps.comptes.models import Profil, Utilisateur
from apps.core.permissions import MATRICE_DROITS
from apps.core.reporting import rapport_ventes
from apps.stock.models import Categorie, Produit, Unite
from apps.stock.services import creer_produit
from apps.validations.models import DemandeValidation, StatutDemande, TypeDemande
from apps.validations.services import decider_demande
from apps.ventes.models import StatutFacture, TypeDocument
from apps.ventes.selectors import factures_visibles
from apps.ventes.services import ajouter_ligne, creer_document, soumettre_document


class RecetteFonctionnelleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.vente = Utilisateur.objects.create_user(
            "recette_vente",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente Recette",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.autre_vente = Utilisateur.objects.create_user(
            "recette_vente2",
            "MotDePasseTresSolide!2026",
            nom_complet="Autre Vente",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.stock = Utilisateur.objects.create_user(
            "recette_stock",
            "MotDePasseTresSolide!2026",
            nom_complet="Stock Recette",
            profil=Profil.STOCK,
            doit_changer_mdp=False,
        )
        cls.caisse = Utilisateur.objects.create_user(
            "recette_caisse",
            "MotDePasseTresSolide!2026",
            nom_complet="Caisse Recette",
            profil=Profil.CAISSE,
            doit_changer_mdp=False,
        )
        cls.responsable = Utilisateur.objects.create_user(
            "recette_resp",
            "MotDePasseTresSolide!2026",
            nom_complet="Responsable Recette",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        cls.categorie = Categorie.objects.create(libelle="Recette matériaux")
        cls.produit = Produit.objects.create(
            designation="Produit recette ciment",
            categorie=cls.categorie,
            unite=Unite.SAC,
            prix_unitaire=1000,
            quantite_stock=Decimal(100),
            seuil_alerte=Decimal(5),
        )
        cls.client_modele = ClientModele.objects.create(
            nom="Client recette", type_client=TypeClient.PARTICULIER
        )
        cls.client_appel_offres = ClientModele.objects.create(
            nom="Client recette appel d'offres", type_client=TypeClient.APPEL_OFFRES
        )

    def _facture(self, *, client=None, createur=None, quantity="2", demander_credit=False):
        facture = creer_document(
            client=client or self.client_modele,
            utilisateur=createur or self.vente,
            type_document=TypeDocument.FACTURE,
        )
        ajouter_ligne(
            facture_id=facture.pk,
            produit_id=self.produit.pk,
            quantite=Decimal(quantity),
            utilisateur=createur or self.vente,
        )
        soumettre_document(
            facture_id=facture.pk,
            utilisateur=createur or self.vente,
            demander_credit=demander_credit,
        )
        return facture

    def _decider_facture(self, facture, accepter=True, motif=""):
        demande = DemandeValidation.objects.get(type_demande=TypeDemande.FACTURE, objet_id=str(facture.pk))
        decider_demande(demande_id=demande.pk, decideur=self.responsable, accepter=accepter, motif=motif)
        facture.refresh_from_db()
        return facture

    def test_01_creation_produit_stocke_une_quantite_initiale_nulle(self):
        produit = creer_produit(
            utilisateur=self.stock,
            designation="Produit ajouté recette",
            categorie=self.categorie,
            unite=Unite.PIECE,
            prix_unitaire=1200,
            seuil_alerte=1,
        )
        self.assertEqual(produit.quantite_stock, Decimal(0))

    def test_02_reception_validee_maj_stock(self):
        fournisseur = Fournisseur.objects.create(nom="Fournisseur recette réception")
        commande = creer_commande(fournisseur=fournisseur, utilisateur=self.stock)
        ajouter_ligne_commande(
            commande_id=commande.pk, produit=self.produit, quantite=Decimal(5), prix_unitaire=900
        )
        soumettre_commande(commande_id=commande.pk, utilisateur=self.stock)
        commande.refresh_from_db()
        demande = DemandeValidation.objects.get(type_demande=TypeDemande.COMMANDE, objet_id=str(commande.pk))
        decider_demande(demande_id=demande.pk, decideur=self.responsable, accepter=True)
        ligne = commande.lignes.get(produit=self.produit)
        reception = creer_reception(
            commande_id=commande.pk, quantites={str(ligne.pk): Decimal(5)}, utilisateur=self.stock
        )
        demande_reception = DemandeValidation.objects.get(
            type_demande=TypeDemande.RECEPTION, objet_id=str(reception.pk)
        )
        decider_demande(demande_id=demande_reception.pk, decideur=self.responsable, accepter=True)
        self.produit.refresh_from_db()
        self.assertEqual(self.produit.quantite_stock, Decimal(105))
        self.assertEqual(commande.receptions.get(pk=reception.pk).validee, True)

    def test_03_facture_soumise_attend_validation(self):
        facture = self._facture()
        facture.refresh_from_db()
        self.assertEqual(facture.statut, StatutFacture.EN_ATTENTE_VALIDATION)
        self.assertTrue(
            DemandeValidation.objects.filter(
                objet_id=str(facture.pk), statut=StatutDemande.EN_ATTENTE
            ).exists()
        )

    def test_04_responsable_valide_une_facture(self):
        facture = self._decider_facture(self._facture())
        self.assertEqual(facture.statut, StatutFacture.VALIDEE)
        self.assertEqual(facture.validateur_id, self.responsable.pk)

    def test_05_paiement_finalise_vente_et_sort_le_stock(self):
        facture = self._decider_facture(self._facture())
        avant = self.produit.quantite_stock
        encaisser(
            facture_id=facture.pk,
            montant=facture.total_net,
            moyen="ESPECES",
            caissier=self.caisse,
            cle_idempotence=uuid4(),
        )
        facture.refresh_from_db()
        self.produit.refresh_from_db()
        self.assertEqual(facture.statut, StatutFacture.PAYEE)
        self.assertEqual(self.produit.quantite_stock, avant - Decimal(2))

    def test_06_credit_est_reserve_aux_appels_offres_et_suivi(self):
        facture = self._facture(client=self.client_appel_offres, quantity="3", demander_credit=True)
        facture = self._decider_facture(facture)
        self.assertEqual(facture.statut, StatutFacture.A_CREDIT)
        self.assertEqual(facture.montant_restant_du, facture.total_net)

    def test_07_paiement_est_associe_a_facture_et_recu(self):
        facture = self._decider_facture(self._facture())
        paiement = encaisser(
            facture_id=facture.pk,
            montant=facture.total_net,
            moyen="MOBILE_MONEY",
            caissier=self.caisse,
            cle_idempotence=uuid4(),
            reference_transaction="SIM-RECETTE-001",
        )
        self.assertEqual(Paiement.objects.get(pk=paiement.pk).facture_id, facture.pk)
        self.assertTrue(paiement.numero_recu.startswith("REC-"))

    def test_08_arret_journalier_verrouille_les_paiements(self):
        facture = self._decider_facture(self._facture())
        arreter_caisse(utilisateur=self.caisse)
        with self.assertRaises(ErreurCaisse):
            encaisser(
                facture_id=facture.pk,
                montant=facture.total_net,
                moyen="ESPECES",
                caissier=self.caisse,
                cle_idempotence=uuid4(),
            )

    def test_09_commande_fournisseur_exige_validation_responsable(self):
        fournisseur = Fournisseur.objects.create(nom="Fournisseur recette commande")
        commande = creer_commande(fournisseur=fournisseur, utilisateur=self.stock)
        ajouter_ligne_commande(
            commande_id=commande.pk, produit=self.produit, quantite=Decimal(12), prix_unitaire=900
        )
        soumettre_commande(commande_id=commande.pk, utilisateur=self.stock)
        commande.refresh_from_db()
        self.assertEqual(commande.statut, StatutCommande.EN_ATTENTE_VALIDATION)
        demande = DemandeValidation.objects.get(type_demande=TypeDemande.COMMANDE, objet_id=str(commande.pk))
        decider_demande(demande_id=demande.pk, decideur=self.responsable, accepter=True)
        commande.refresh_from_db()
        self.assertEqual(commande.statut, StatutCommande.VALIDEE)

    def test_10_vente_ne_consulte_que_ses_factures(self):
        facture_1 = creer_document(
            client=self.client_modele, utilisateur=self.vente, type_document=TypeDocument.FACTURE
        )
        facture_2 = creer_document(
            client=self.client_modele, utilisateur=self.autre_vente, type_document=TypeDocument.FACTURE
        )
        visibles = factures_visibles(self.vente)
        self.assertTrue(visibles.filter(pk=facture_1.pk).exists())
        self.assertFalse(visibles.filter(pk=facture_2.pk).exists())
        self.assertEqual(len(MATRICE_DROITS), 6)

    def test_11_rapport_vente_est_filtre_par_vendeur(self):
        facture = creer_document(
            client=self.client_modele, utilisateur=self.vente, type_document=TypeDocument.FACTURE
        )
        facture.total_net = Decimal(2500)
        facture.statut = StatutFacture.PAYEE
        facture.save(update_fields=["total_net", "statut"])
        autre = creer_document(
            client=self.client_modele, utilisateur=self.autre_vente, type_document=TypeDocument.FACTURE
        )
        autre.total_net = Decimal(9000)
        autre.statut = StatutFacture.PAYEE
        autre.save(update_fields=["total_net", "statut"])
        debut = facture.date_creation.date()
        rapport = rapport_ventes(self.vente, debut, debut)
        self.assertEqual(list(rapport["factures"].values_list("pk", flat=True)), [facture.pk])
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(reverse("rapport", args=["ventes"]))
        self.assertEqual(response.status_code, 200)
