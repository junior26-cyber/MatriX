from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.clients.models import Client as ClientModele
from apps.comptes.models import Profil, Utilisateur
from apps.core.chart_selectors import graphiques_tableau_de_bord
from apps.stock.models import Categorie, Produit, Unite
from apps.ventes.models import Facture, LigneFacture, StatutFacture, TypeDocument


class ApiGraphiqueRapportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.vente = Utilisateur.objects.create_user(
            "chart_vente_a",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente A",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.autre_vente = Utilisateur.objects.create_user(
            "chart_vente_b",
            "MotDePasseTresSolide!2026",
            nom_complet="Vente B",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        cls.stock = Utilisateur.objects.create_user(
            "chart_stock",
            "MotDePasseTresSolide!2026",
            nom_complet="Stock",
            profil=Profil.STOCK,
            doit_changer_mdp=False,
        )
        cls.caisse = Utilisateur.objects.create_user(
            "chart_caisse",
            "MotDePasseTresSolide!2026",
            nom_complet="Caisse",
            profil=Profil.CAISSE,
            doit_changer_mdp=False,
        )
        cls.responsable = Utilisateur.objects.create_user(
            "chart_responsable",
            "MotDePasseTresSolide!2026",
            nom_complet="Responsable",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        cls.device = TOTPDevice.objects.create(user=cls.responsable, name="Recette graphique", confirmed=True)
        cls.client = ClientModele.objects.create(nom="Client graphique")
        categorie = Categorie.objects.create(libelle="CatÃ©gorie graphique")
        cls.produit_a = Produit.objects.create(
            designation="Ciment vendeur A",
            categorie=categorie,
            unite=Unite.SAC,
            prix_unitaire=1000,
            quantite_stock=Decimal(10),
        )
        cls.produit_b = Produit.objects.create(
            designation="Fer vendeur B",
            categorie=categorie,
            unite=Unite.BARRE,
            prix_unitaire=2000,
            quantite_stock=Decimal(10),
        )
        cls._facture(cls.vente, cls.produit_a, "FA-CHART-A")
        cls._facture(cls.autre_vente, cls.produit_b, "FA-CHART-B")

    @classmethod
    def _facture(cls, vendeur, produit, numero):
        facture = Facture.objects.create(
            numero=numero,
            type_document=TypeDocument.FACTURE,
            statut=StatutFacture.PAYEE,
            client=cls.client,
            createur=vendeur,
            total_net=Decimal(1000),
        )
        LigneFacture.objects.create(
            facture=facture,
            produit=produit,
            designation=produit.designation,
            unite=produit.unite,
            quantite=Decimal(1),
            prix_unitaire=Decimal(1000),
            total_ligne=Decimal(1000),
        )

    def test_vente_api_ne_retourne_que_ses_produits(self):
        client_http = Client()
        client_http.force_login(self.vente)
        aujourd_hui = timezone.localdate()
        response = client_http.get(
            reverse("rapport_graphique_api", args=["ventes"]),
            {"periode": "personnalisee", "debut": aujourd_hui.isoformat(), "fin": aujourd_hui.isoformat()},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["labels"], ["Ciment vendeur A"])

    def test_api_refuse_une_session_anonyme(self):
        response = Client().get(reverse("rapport_graphique_api", args=["ventes"]))
        self.assertEqual(response.status_code, 302)

    def test_api_refuse_un_module_hors_perimetre_du_profil(self):
        client_http = Client()
        client_http.force_login(self.stock)
        response = client_http.get(reverse("rapport_graphique_api", args=["ventes"]))
        self.assertEqual(response.status_code, 403)

    def test_api_rejette_une_periode_invalide(self):
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(
            reverse("rapport_graphique_api", args=["ventes"]), {"periode": "nimportequoi"}
        )
        self.assertEqual(response.status_code, 400)

    def test_vente_ne_peut_consulter_rapport_stock(self):
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(reverse("rapport_graphique_api", args=["stock"]))
        self.assertEqual(response.status_code, 403)

    def test_tableau_de_bord_est_disponible_aux_quatre_profils(self):
        url = reverse("dashboard_graphique_api")
        for user in [self.vente, self.stock, self.caisse, self.responsable]:
            client_http = Client()
            client_http.force_login(user)
            if user == self.responsable:
                session = client_http.session
                session["otp_device_id"] = self.device.persistent_id
                session.save()
            response = client_http.get(url, {"periode": "30jours"})
            self.assertEqual(response.status_code, 200, user.profil)
            self.assertTrue(response.json()["graphiques"], user.profil)

    def test_graphique_du_tableau_de_bord_vente_garde_son_perimetre(self):
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(reverse("dashboard_graphique_api"), {"periode": "12mois"})
        graphiques = response.json()["graphiques"]
        produits = next(chart for chart in graphiques if chart["id"] == "produits-vendus")
        self.assertEqual(produits["labels"], ["Ciment vendeur A"])

    def test_recherche_vente_ne_retourne_pas_les_factures_d_un_autre_vendeur(self):
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(reverse("recherche_api"), {"q": "FA-CHART"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["titre"] for row in response.json()["resultats"]], ["FA-CHART-A"])

    def test_recherche_anonyme_est_refusee(self):
        response = Client().get(reverse("recherche_api"), {"q": "Ciment"})
        self.assertEqual(response.status_code, 302)

    def test_recherche_refuse_une_requete_trop_longue(self):
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(reverse("recherche_api"), {"q": "x" * 101})
        self.assertEqual(response.status_code, 400)

    def test_rapport_conserve_csp_stricte_et_scripts_auto_heberges(self):
        client_http = Client()
        client_http.force_login(self.vente)
        response = client_http.get(reverse("rapport", args=["ventes"]))
        self.assertEqual(response.status_code, 200)
        policy = response.get("Content-Security-Policy", "")
        self.assertIn("script-src 'self'", policy)
        html = response.content.decode()
        self.assertIn("/static/js/charts/config.js", html)
        self.assertIn("/static/vendor/chart.umd.min.js", html)
        self.assertTrue((Path(__file__).resolve().parents[3] / "static/vendor/chart.umd.min.js").is_file())
        self.assertIn("/static/js/app.js", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("cdn.", html)

    def test_tableau_de_bord_html_est_rendu_pour_chaque_profil(self):
        for user in [self.vente, self.stock, self.caisse, self.responsable]:
            client_http = Client()
            client_http.force_login(user)
            if user == self.responsable:
                session = client_http.session
                session["otp_device_id"] = self.device.persistent_id
                session.save()
            response = client_http.get(reverse("accueil"))
            self.assertEqual(response.status_code, 200, user.profil)
            self.assertContains(response, "data-dashboard-chart-list")

    def test_agregations_vente_sont_en_nombres_constants_de_requetes(self):
        debut = timezone.localdate() - timedelta(days=30)
        fin = timezone.localdate()
        with self.assertNumQueries(5):
            graphiques_tableau_de_bord(self.vente, debut, fin)
