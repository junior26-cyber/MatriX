from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.approvisionnement.forecasting import calculer_previsions_stock
from apps.approvisionnement.models import CommandeFournisseur, Fournisseur, StatutCommande
from apps.comptes.models import Profil, Utilisateur
from apps.stock.models import Categorie, MouvementStock, Produit, TypeMouvement, Unite


class PrevisionRuptureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.stock = Utilisateur.objects.create_user(
            "prev_stock",
            "MotDePasseTresSolide!2026",
            nom_complet="Stock Prev",
            profil=Profil.STOCK,
            doit_changer_mdp=False,
        )
        cls.vente = Utilisateur.objects.create_user(
            "prev_vente",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente Prev",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.responsable = Utilisateur.objects.create_user(
            "prev_resp",
            "MotDePasseTresSolide!2026",
            nom_complet="Resp Prev",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        cls.device = TOTPDevice.objects.create(user=cls.responsable, name="Prev TOTP", confirmed=True)
        cls.categorie = Categorie.objects.create(libelle="Ciment Prev")
        cls.fournisseur = Fournisseur.objects.create(nom="Cimenterie Prev")

        cls.prod_rupture = Produit.objects.create(
            designation="Ciment en rupture",
            categorie=cls.categorie,
            unite=Unite.SAC,
            prix_unitaire=5000,
            quantite_stock=Decimal(0),
            seuil_alerte=Decimal(10),
        )
        cls.prod_critique = Produit.objects.create(
            designation="Fer critique",
            categorie=cls.categorie,
            unite=Unite.BARRE,
            prix_unitaire=7000,
            quantite_stock=Decimal(12),
            seuil_alerte=Decimal(5),
        )
        # 60 sorties sur 30 jours => 2/jour => 12/2 = 6 jours d'autonomie => CRITIQUE
        MouvementStock.objects.create(
            produit=cls.prod_critique,
            type_mouvement=TypeMouvement.SORTIE,
            quantite=Decimal(60),
            motif="Sortie test",
            utilisateur=cls.stock,
        )
        cls.prod_sain = Produit.objects.create(
            designation="Carrelage sain",
            categorie=cls.categorie,
            unite=Unite.M2,
            prix_unitaire=9000,
            quantite_stock=Decimal(200),
            seuil_alerte=Decimal(10),
        )

    def test_calcul_previsions_classe_les_risques(self):
        data = calculer_previsions_stock(cible_jours=30)
        by_name = {item["produit"].designation: item for item in data["lignes"]}

        self.assertEqual(by_name["Ciment en rupture"]["risque"], "RUPTURE")
        self.assertTrue(by_name["Ciment en rupture"]["a_commander"])
        self.assertEqual(by_name["Ciment en rupture"]["quantite_suggeree"], Decimal(20))

        self.assertEqual(by_name["Fer critique"]["risque"], "CRITIQUE")
        self.assertEqual(by_name["Fer critique"]["jours_restants"], Decimal("6.0"))
        self.assertEqual(by_name["Fer critique"]["quantite_suggeree"], Decimal(48))

        self.assertEqual(by_name["Carrelage sain"]["risque"], "SAIN")
        self.assertFalse(by_name["Carrelage sain"]["a_commander"])
        self.assertEqual(data["nb_rupture"], 1)
        self.assertEqual(data["nb_critique"], 1)
        self.assertEqual(data["nb_a_commander"], 2)

    def test_brouillon_1_clic_cree_commande_sans_modifier_stock(self):
        client = Client()
        client.force_login(self.stock)
        avant_stock = self.prod_critique.quantite_stock

        response = client.post(
            reverse("preparer_commande_prevision"),
            {
                "fournisseur": str(self.fournisseur.pk),
                "cible_jours": "30",
                "produit_ids": [str(self.prod_rupture.pk), str(self.prod_critique.pk)],
            },
        )
        self.assertEqual(response.status_code, 302)
        commande = CommandeFournisseur.objects.get(fournisseur=self.fournisseur)
        self.assertEqual(commande.statut, StatutCommande.BROUILLON)
        self.assertEqual(commande.lignes.count(), 2)
        self.prod_critique.refresh_from_db()
        self.assertEqual(self.prod_critique.quantite_stock, avant_stock)

    def test_permissions_et_csp_previsions(self):
        # Anonyme redirigé
        self.assertEqual(Client().get(reverse("previsions_rupture")).status_code, 302)
        # Vente refusé
        client_vente = Client()
        client_vente.force_login(self.vente)
        self.assertEqual(client_vente.get(reverse("previsions_rupture")).status_code, 403)
        # Responsable peut consulter mais pas créer le brouillon
        client_resp = Client()
        client_resp.force_login(self.responsable)
        session = client_resp.session
        session["otp_device_id"] = self.device.persistent_id
        session.save()
        res_get = client_resp.get(reverse("previsions_rupture"))
        self.assertEqual(res_get.status_code, 200)
        html = res_get.content.decode()
        self.assertIn("Ciment en rupture", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("style=", html)
        res_post = client_resp.post(
            reverse("preparer_commande_prevision"),
            {"fournisseur": str(self.fournisseur.pk), "cible_jours": "30"},
        )
        self.assertEqual(res_post.status_code, 403)
