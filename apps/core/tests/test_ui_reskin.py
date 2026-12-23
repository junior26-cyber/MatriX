from decimal import Decimal
from uuid import uuid4

from django.test import Client, TestCase
from django.urls import reverse
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.caisse.services import arreter_caisse, encaisser
from apps.clients.models import Client as ClientModele
from apps.clients.models import TypeClient
from apps.comptes.models import Profil, Utilisateur
from apps.core.templatetags.matrix_ui import fcfa, quantite_fr, statut_variant
from apps.stock.models import Categorie, Produit, Unite
from apps.validations.models import DemandeValidation, TypeDemande
from apps.validations.services import decider_demande
from apps.ventes.models import TypeDocument
from apps.ventes.services import ajouter_ligne, creer_document, soumettre_document


class UiReskinAndChartAdapterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.vente = Utilisateur.objects.create_user(
            "ui_vente",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente UI",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.stock = Utilisateur.objects.create_user(
            "ui_stock",
            "MotDePasseTresSolide!2026",
            nom_complet="Stock UI",
            profil=Profil.STOCK,
            doit_changer_mdp=False,
        )
        cls.caisse = Utilisateur.objects.create_user(
            "ui_caisse",
            "MotDePasseTresSolide!2026",
            nom_complet="Caisse UI",
            profil=Profil.CAISSE,
            doit_changer_mdp=False,
        )
        cls.responsable = Utilisateur.objects.create_user(
            "ui_resp",
            "MotDePasseTresSolide!2026",
            nom_complet="Responsable UI",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        cls.device = TOTPDevice.objects.create(user=cls.responsable, name="UI TOTP", confirmed=True)
        cls.categorie = Categorie.objects.create(libelle="Ciment UI")
        cls.produit = Produit.objects.create(
            designation="Ciment CPJ 35",
            categorie=cls.categorie,
            unite=Unite.SAC,
            prix_unitaire=5200,
            quantite_stock=Decimal(15),
            seuil_alerte=Decimal(20),
        )
        cls.client_part = ClientModele.objects.create(
            nom="Client UI Particulier", type_client=TypeClient.PARTICULIER
        )
        cls.client_ao = ClientModele.objects.create(
            nom="Client UI AO", type_client=TypeClient.APPEL_OFFRES
        )

        # Facture payée (CA encaissé < 200 000 FCFA)
        f_payee = creer_document(
            client=cls.client_part, utilisateur=cls.vente, type_document=TypeDocument.FACTURE
        )
        ajouter_ligne(
            facture_id=f_payee.pk, produit_id=cls.produit.pk, quantite=Decimal(2), utilisateur=cls.vente
        )
        soumettre_document(facture_id=f_payee.pk, utilisateur=cls.vente)
        demande1 = DemandeValidation.objects.get(type_demande=TypeDemande.FACTURE, objet_id=str(f_payee.pk))
        decider_demande(demande_id=demande1.pk, decideur=cls.responsable, accepter=True)
        encaisser(
            facture_id=f_payee.pk,
            montant=Decimal(10400),
            moyen="ESPECES",
            caissier=cls.caisse,
            cle_idempotence=uuid4(),
        )
        cls.facture_payee = f_payee

        # Facture à crédit AO (Créances)
        f_credit = creer_document(
            client=cls.client_ao, utilisateur=cls.vente, type_document=TypeDocument.FACTURE
        )
        ajouter_ligne(
            facture_id=f_credit.pk, produit_id=cls.produit.pk, quantite=Decimal(3), utilisateur=cls.vente
        )
        soumettre_document(facture_id=f_credit.pk, utilisateur=cls.vente, demander_credit=True)
        demande2 = DemandeValidation.objects.get(type_demande=TypeDemande.FACTURE, objet_id=str(f_credit.pk))
        decider_demande(demande_id=demande2.pk, decideur=cls.responsable, accepter=True)

    def _login_responsable(self):
        client = Client()
        client.force_login(self.responsable)
        session = client.session
        session["otp_device_id"] = self.device.persistent_id
        session.save()
        return client

    def test_helpers_formatage_fcfa_et_statuts(self):
        self.assertEqual(fcfa(1450000), "1\u00a0450\u00a0000 FCFA")
        self.assertEqual(quantite_fr(Decimal("10.000")), "10")
        self.assertEqual(quantite_fr(Decimal("10.500")), "10,5")
        statuts_attendus = {
            "Brouillon": "neutral",
            "En attente de validation": "warning",
            "Validée": "success",
            "Payée": "success",
            "À crédit": "info",
            "Soldée": "success",
            "Rejetée": "danger",
            "Réceptionnée": "success",
            "En cours": "info",
            "Écarts identifiés": "warning",
            "Validé": "success",
        }
        for label, expected in statuts_attendus.items():
            self.assertEqual(statut_variant(label), expected, label)

    def test_responsable_recoit_les_4_graphiques_dynamiques(self):
        client = self._login_responsable()
        response = client.get(reverse("dashboard_graphique_api"), {"periode": "30jours"})
        self.assertEqual(response.status_code, 200)
        graphiques = {g["id"]: g for g in response.json()["graphiques"]}
        self.assertIn("ca-vs-creances", graphiques)
        self.assertEqual(graphiques["ca-vs-creances"]["type"], "mixed")
        self.assertIn("series_mixed", graphiques["ca-vs-creances"])
        self.assertIn("produits-vendus", graphiques)
        self.assertEqual(graphiques["produits-vendus"]["orientation"], "horizontal")
        self.assertIn("paiements-moyen", graphiques)
        self.assertEqual(graphiques["paiements-moyen"]["seuil_caisse"], 200_000)
        self.assertIn("sante-stock", graphiques)
        self.assertTrue(graphiques["sante-stock"]["seuils"])

    def test_topbar_et_caisse_affichent_seuil_et_verrouillage(self):
        client = Client()
        client.force_login(self.caisse)
        response = client.get(reverse("tableau_caisse"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("200\u00a0000 FCFA", html)
        self.assertIn("caisse-float-pill", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("style=", html)

        arreter_caisse(utilisateur=self.caisse)
        response_locked = client.get(reverse("tableau_caisse"))
        self.assertIn("Verrouillée après clôture", response_locked.content.decode())

    def test_timeline_audit_est_affichee_sur_detail_facture(self):
        client = self._login_responsable()
        response = client.get(reverse("detail_facture", args=[self.facture_payee.pk]))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Traçabilité", html)
        self.assertIn("audit-timeline", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("style=", html)
