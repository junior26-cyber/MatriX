"""Force le mot de passe initial et le TOTP pour les comptes sensibles."""

from django.shortcuts import redirect
from django_otp.plugins.otp_totp.models import TOTPDevice

from .models import Profil


class GardeCompteMiddleware:
    """Impose les étapes de sécurité avant l'accès aux modules protégés."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated:
            path = request.path_info
            changement_mdp_route = path.startswith(("/compte/mot-de-passe/", "/deconnexion/", "/connexion/"))
            if user.doit_changer_mdp and not changement_mdp_route:
                return redirect("changer_mot_de_passe")
            sensible = user.profil == Profil.RESPONSABLE or user.est_admin_technique
            parcours_2fa = path.startswith(
                ("/compte/2fa/", "/deconnexion/", "/connexion/", "/compte/mot-de-passe/")
            )
            if sensible and not user.doit_changer_mdp and not user.is_verified() and not parcours_2fa:
                deja_enrole = TOTPDevice.objects.filter(user=user, confirmed=True).exists()
                return redirect("verifier_2fa" if deja_enrole else "configurer_2fa")
            if (
                not sensible
                and not user.doit_changer_mdp
                and not user.is_verified()
                and not parcours_2fa
                and TOTPDevice.objects.filter(user=user, confirmed=True).exists()
            ):
                return redirect("verifier_2fa")
        return self.get_response(request)
