from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.test import Client, RequestFactory, TestCase
from django.urls import resolve, reverse
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.comptes.models import Profil, Utilisateur
from apps.core.permissions import MATRICE_DROITS, permission_autorisee, profils_requis
from apps.journal.models import JournalAudit
from apps.journal.services import enregistrer_evenement, verifier_chaine


class SecuriteComptesTests(TestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            "vendeuse",
            "MotDePasseTresSolide!2026",
            nom_complet="Awa Mensah",
            profil=Profil.VENTE,
            doit_changer_mdp=False,
        )
        self.client = Client()

    def test_mot_de_passe_est_hash_en_argon2(self):
        self.assertTrue(self.utilisateur.password.startswith("argon2$"))

    def test_matrice_centralisee_refuse_les_droits_non_declares(self):
        self.assertTrue(permission_autorisee(Profil.VENTE, "factures", "gerer_propres"))
        self.assertTrue(permission_autorisee(Profil.RESPONSABLE, "validation", "valider"))
        self.assertFalse(permission_autorisee(Profil.VENTE, "validation", "valider"))
        self.assertFalse(permission_autorisee(Profil.CAISSE, "approvisionnement", "gerer"))
        self.assertFalse(permission_autorisee(Profil.VENTE, "module_inconnu", "gerer"))
        self.assertTrue(permission_autorisee(Profil.VENTE, "rapports", "ventes_propres"))
        self.assertTrue(permission_autorisee(Profil.RESPONSABLE, "rapports", "stock"))
        self.assertFalse(permission_autorisee(Profil.VENTE, "rapports", "stock"))
        self.assertEqual(len(MATRICE_DROITS), 6)

    def test_connexion_valide_ouvre_une_session(self):
        response = self.client.post(
            reverse("connexion"),
            {"username": "vendeuse", "password": "MotDePasseTresSolide!2026"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/")
        self.assertTrue(self.client.get("/").wsgi_request.user.is_authenticated)

    def test_changement_initial_du_mot_de_passe_est_impose(self):
        self.utilisateur.doit_changer_mdp = True
        self.utilisateur.save(update_fields=["doit_changer_mdp"])
        self.client.force_login(self.utilisateur)
        response = self.client.get("/")
        self.assertRedirects(response, reverse("changer_mot_de_passe"), fetch_redirect_response=False)

    def test_un_profil_non_autorise_est_refuse_et_trace(self):
        @profils_requis(Profil.RESPONSABLE)
        def vue_protegee(request):
            return None

        request = RequestFactory().get("/gestion-sensible/")
        request.user = self.utilisateur
        with self.assertRaises(PermissionDenied):
            vue_protegee(request)
        self.assertTrue(JournalAudit.objects.filter(action="ACCES_REFUSE").exists())

    def test_responsable_sans_totp_est_redirige_vers_le_configuration(self):
        responsable = Utilisateur.objects.create_user(
            "direction",
            "MotDePasseTresSolide!2026",
            nom_complet="Ama Kossi",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        self.client.force_login(responsable)
        response = self.client.get("/")
        self.assertRedirects(response, reverse("configurer_2fa"), fetch_redirect_response=False)

    def test_configuration_totp_cree_les_codes_de_secours(self):
        responsable = Utilisateur.objects.create_user(
            "boss",
            "MotDePasseTresSolide!2026",
            nom_complet="Kossi Mensah",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        self.client.force_login(responsable)
        response = self.client.get(reverse("configurer_2fa"))
        self.assertEqual(response.status_code, 200)
        appareil = TOTPDevice.objects.get(user=responsable, confirmed=False)
        code = totp(appareil.bin_key, appareil.step, appareil.t0, appareil.digits, appareil.drift)
        response = self.client.post(reverse("configurer_2fa"), {"code": str(code).zfill(appareil.digits)})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(TOTPDevice.objects.get(pk=appareil.pk).confirmed)
        self.assertEqual(response.context["codes"].__len__(), 10)
        self.assertTrue(verifier_chaine()[0])

    def test_responsable_doit_valider_totp_avant_le_tableau_de_bord(self):
        responsable = Utilisateur.objects.create_user(
            "responsable2",
            "MotDePasseTresSolide!2026",
            nom_complet="Komi Agbo",
            profil=Profil.RESPONSABLE,
            doit_changer_mdp=False,
        )
        appareil = TOTPDevice.objects.create(user=responsable, name="MatriX", confirmed=True)
        self.client.force_login(responsable)
        response = self.client.get("/")
        self.assertRedirects(response, reverse("verifier_2fa"), fetch_redirect_response=False)
        code = totp(appareil.bin_key, appareil.step, appareil.t0, appareil.digits, appareil.drift)
        response = self.client.post(reverse("verifier_2fa"), {"code": str(code).zfill(appareil.digits)})
        self.assertRedirects(response, reverse("accueil"), fetch_redirect_response=False)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_vente_peut_activer_totp_et_est_challenge_apres_reconnexion(self):
        self.client.force_login(self.utilisateur)
        response = self.client.get(reverse("configurer_2fa"))
        self.assertEqual(response.status_code, 200)
        appareil = TOTPDevice.objects.get(user=self.utilisateur, confirmed=False)
        code = totp(appareil.bin_key, appareil.step, appareil.t0, appareil.digits, appareil.drift)
        response = self.client.post(reverse("configurer_2fa"), {"code": str(code).zfill(appareil.digits)})
        self.assertEqual(response.status_code, 200)
        self.client.logout()
        self.client.force_login(self.utilisateur)
        response = self.client.get("/")
        self.assertRedirects(response, reverse("verifier_2fa"), fetch_redirect_response=False)

    def test_empreinte_audit_est_append_only(self):
        entree = enregistrer_evenement("TEST", utilisateur=self.utilisateur)
        entree.action = "MODIFIE"
        with self.assertRaises(ValueError):
            entree.save()
        with self.assertRaises(ValueError):
            entree.delete()
        self.assertTrue(verifier_chaine()[0])

    def test_routes_protegees_declarent_une_permission(self):
        noms_routes = [
            "accueil",
            "liste_comptes",
            "creer_compte",
            "reinitialiser_mot_de_passe",
            "changer_statut_compte",
        ]
        for nom_route in noms_routes:
            with self.subTest(route=nom_route):
                chemin = reverse(
                    nom_route,
                    kwargs={"utilisateur_id": 1}
                    if nom_route in {"reinitialiser_mot_de_passe", "changer_statut_compte"}
                    else None,
                )
                self.assertTrue(hasattr(resolve(chemin).func, "profils_autorises"))

    def test_sessions_expirent_apres_trente_minutes_d_inactivite(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 1800)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")

    def test_axes_verrouille_apres_cinq_echecs(self):
        for _ in range(5):
            self.client.post(
                reverse("connexion"),
                {"username": "vendeuse", "password": "mot-de-passe-incorrect"},
            )
        self.assertTrue(JournalAudit.objects.filter(action="COMPTE_VERROUILLE").exists())
