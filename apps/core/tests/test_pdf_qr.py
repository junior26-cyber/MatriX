from decimal import Decimal
from uuid import uuid4

from django.test import Client, TestCase
from django.urls import reverse
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.caisse.services import encaisser
from apps.clients.models import Client as ClientModele
from apps.clients.models import TypeClient
from apps.comptes.models import Profil, Utilisateur
from apps.core.authenticity import (
    calculer_signature_document,
    formater_code_controle,
    masquer_nom_client,
    verifier_signature_document,
)
from apps.core.qr import generer_matrice_qr, generer_qr_svg
from apps.stock.models import Categorie, Produit, Unite
from apps.validations.models import DemandeValidation, TypeDemande
from apps.validations.services import decider_demande
from apps.ventes.models import TypeDocument
from apps.ventes.services import ajouter_ligne, creer_document, soumettre_document


class PdfEtQrAuthenticiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.vente_a = Utilisateur.objects.create_user(
            "pdf_vente_a",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente A",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.vente_b = Utilisateur.objects.create_user(
            "pdf_vente_b",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente B",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.stock = Utilisateur.objects.create_user(
            "pdf_stock",
            "MotDePasseTresSolide!2026",
            nom_complet="Stock PDF",
            profil=Profil.STOCK,
            doit_changer_mdp=False,
        )
        cls.caisse = Utilisateur.objects.create_user(
            "pdf_caisse",
            "MotDePasseTresSolide!2026",
            nom_complet="Caisse PDF",
            profil=Profil.CAISSE,
            doit_changer_mdp=False,
        )
        cls.responsable = Utilisateur.objects.create_user(
            "pdf_resp",
            "MotDePasseTresSolide!2026",
            nom_complet="Responsable PDF",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        cls.device = TOTPDevice.objects.create(user=cls.responsable, name="PDF TOTP", confirmed=True)
        cls.categorie = Categorie.objects.create(libelle="Matériaux PDF")
        cls.produit = Produit.objects.create(
            designation="Ciment CPJ 35 — sac 50 kg",
            categorie=cls.categorie,
            unite=Unite.SAC,
            prix_unitaire=5200,
            quantite_stock=Decimal(50),
            seuil_alerte=Decimal(10),
        )
        cls.client_obj = ClientModele.objects.create(
            nom="Entreprise Togo Habitat",
            type_client=TypeClient.APPEL_OFFRES,
            telephone="90 11 22 33",
        )
        facture = creer_document(
            client=cls.client_obj, utilisateur=cls.vente_a, type_document=TypeDocument.FACTURE
        )
        ajouter_ligne(
            facture_id=facture.pk, produit_id=cls.produit.pk, quantite=Decimal(4), utilisateur=cls.vente_a
        )
        soumettre_document(facture_id=facture.pk, utilisateur=cls.vente_a)
        demande = DemandeValidation.objects.get(type_demande=TypeDemande.FACTURE, objet_id=str(facture.pk))
        decider_demande(demande_id=demande.pk, decideur=cls.responsable, accepter=True)
        facture.refresh_from_db()
        cls.facture = facture
        cls.paiement = encaisser(
            facture_id=facture.pk,
            montant=facture.total_net,
            moyen="MOBILE_MONEY",
            caissier=cls.caisse,
            cle_idempotence=uuid4(),
            reference_transaction="TMONEY-TEST-01",
        )
        facture.refresh_from_db()
        cls.facture = facture

    def _login_resp(self):
        client = Client()
        client.force_login(self.responsable)
        session = client.session
        session["otp_device_id"] = self.device.persistent_id
        session.save()
        return client

    def test_signature_hmac_et_masquage(self):
        sig = calculer_signature_document("facture", self.facture)
        self.assertEqual(len(sig), 24)
        self.assertTrue(verifier_signature_document("facture", self.facture, sig))
        self.assertTrue(verifier_signature_document("facture", self.facture, sig.lower()))
        self.assertFalse(verifier_signature_document("facture", self.facture, "0" * 24))
        self.assertIn("-", formater_code_controle(sig))
        self.assertNotEqual(masquer_nom_client("Entreprise Togo Habitat"), "Entreprise Togo Habitat")

    def test_qr_matrix_et_svg_valides(self):
        url = "https://matrix.local/verifier/facture/12345678-1234-1234-1234-1234567890ab/?sig=ABCDEF"
        matrix = generer_matrice_qr(url)
        size = len(matrix)
        self.assertEqual(size, len(matrix[0]))
        self.assertEqual((size - 17) % 4, 0)
        # Vérifie le coin finder pattern haut-gauche (7x7)
        self.assertTrue(all(matrix[0][c] for c in range(7)))
        self.assertTrue(matrix[3][3])
        svg = generer_qr_svg(url)
        self.assertTrue(svg.startswith("<svg"))
        self.assertIn("shape-rendering=\"crispEdges\"", svg)

    def test_pdf_facture_et_recu_generes_cote_serveur(self):
        client = Client()
        client.force_login(self.vente_a)
        res_fac = client.get(reverse("telecharger_facture_pdf", args=[self.facture.pk]))
        self.assertEqual(res_fac.status_code, 200)
        self.assertEqual(res_fac["Content-Type"], "application/pdf")
        self.assertTrue(res_fac.content.startswith(b"%PDF-1.4"))
        self.assertTrue(res_fac.content.endswith(b"%%EOF\n"))
        self.assertIn(b"CERTIFICAT D'AUTHENTICITE MATRIX", res_fac.content)

        client_caisse = Client()
        client_caisse.force_login(self.caisse)
        res_recu = client_caisse.get(reverse("telecharger_recu_pdf", args=[self.paiement.pk]))
        self.assertEqual(res_recu.status_code, 200)
        self.assertEqual(res_recu["Content-Type"], "application/pdf")
        self.assertTrue(res_recu.content.startswith(b"%PDF-1.4"))
        self.assertTrue(res_recu.content.endswith(b"%%EOF\n"))
        self.assertIn(b"MONTANT ENCAISSE", res_recu.content)

    def test_droits_pdf_et_qr_respectent_perimetre_profils(self):
        # Anonyme refusé
        self.assertEqual(
            Client().get(reverse("telecharger_facture_pdf", args=[self.facture.pk])).status_code, 302
        )
        # Vendeur B ne peut pas télécharger la facture ni le QR du vendeur A
        client_b = Client()
        client_b.force_login(self.vente_b)
        self.assertEqual(
            client_b.get(reverse("telecharger_facture_pdf", args=[self.facture.pk])).status_code, 404
        )
        self.assertEqual(
            client_b.get(reverse("qr_code_document_svg", args=["facture", self.facture.pk])).status_code,
            404,
        )
        # Stock ne peut pas accéder au PDF ni au QR d'un reçu
        client_stock = Client()
        client_stock.force_login(self.stock)
        self.assertEqual(
            client_stock.get(reverse("telecharger_recu_pdf", args=[self.paiement.pk])).status_code, 403
        )
        self.assertEqual(
            client_stock.get(reverse("qr_code_document_svg", args=["recu", self.paiement.pk])).status_code,
            403,
        )

    def test_verification_publique_valide_et_invalide_sans_fuite(self):
        sig = calculer_signature_document("facture", self.facture)
        url_ok = reverse("verifier_document", args=["facture", self.facture.pk])
        res_ok = Client().get(url_ok, {"sig": sig})
        self.assertEqual(res_ok.status_code, 200)
        html_ok = res_ok.content.decode()
        self.assertIn("Document authentique", html_ok)
        self.assertNotIn("Entreprise Togo Habitat", html_ok)
        self.assertNotIn("Ciment CPJ 35", html_ok)
        self.assertNotIn("<script>", html_ok)
        self.assertNotIn("style=", html_ok)

        res_bad = Client().get(url_ok, {"sig": "FAUSSESIGNATURE000000000"})
        self.assertEqual(res_bad.status_code, 400)
        self.assertIn("Vérification échouée", res_bad.content.decode())

        sig_recu = calculer_signature_document("recu", self.paiement)
        res_recu_ok = Client().get(
            reverse("verifier_document", args=["recu", self.paiement.pk]), {"sig": sig_recu}
        )
        self.assertEqual(res_recu_ok.status_code, 200)
        self.assertIn(self.paiement.numero_recu, res_recu_ok.content.decode())

    def test_ecrans_detail_et_recu_affichent_pdf_et_qr_compatibles_csp(self):
        client = self._login_resp()
        res_fac = client.get(reverse("detail_facture", args=[self.facture.pk]))
        self.assertEqual(res_fac.status_code, 200)
        html_fac = res_fac.content.decode()
        self.assertIn(reverse("telecharger_facture_pdf", args=[self.facture.pk]), html_fac)
        self.assertIn(reverse("qr_code_document_svg", args=["facture", self.facture.pk]), html_fac)
        self.assertNotIn("<script>", html_fac)
        self.assertNotIn("style=", html_fac)

        res_recu = client.get(reverse("detail_recu", args=[self.paiement.pk]))
        self.assertEqual(res_recu.status_code, 200)
        html_recu = res_recu.content.decode()
        self.assertIn(reverse("telecharger_recu_pdf", args=[self.paiement.pk]), html_recu)
        self.assertIn(reverse("qr_code_document_svg", args=["recu", self.paiement.pk]), html_recu)
        self.assertNotIn("<script>", html_recu)
        self.assertNotIn("style=", html_recu)
