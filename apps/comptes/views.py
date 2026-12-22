"""Vues d'authentification, de double authentification et de comptes."""

from urllib.parse import parse_qs, urlparse

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.decorators import method_decorator
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods
from django_otp import login as otp_login
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice
from django_ratelimit.decorators import ratelimit

from apps.core.permissions import admin_technique_requis
from apps.journal.services import enregistrer_evenement

from .forms import (
    ChangementMotDePasseForm,
    CodeTOTPForm,
    CreationUtilisateurForm,
    ReinitialisationMotDePasseForm,
)
from .models import Utilisateur


@method_decorator(ratelimit(key="ip", rate="10/m", method="POST", block=True), name="dispatch")
class ConnexionView(LoginView):
    template_name = "comptes/connexion.html"


@login_required
@ratelimit(key="user", rate="5/m", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def changer_mot_de_passe(request):
    form = ChangementMotDePasseForm(user=request.user, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        utilisateur.doit_changer_mdp = False
        utilisateur.save(update_fields=["password", "doit_changer_mdp"])
        update_session_auth_hash(request, utilisateur)
        enregistrer_evenement(
            "MOT_DE_PASSE_MODIFIE", utilisateur=utilisateur, adresse_ip=request.META.get("REMOTE_ADDR")
        )
        messages.success(request, "Votre mot de passe a été modifié.")
        return redirect("accueil")
    return render(request, "comptes/mot_de_passe.html", {"form": form})


def _appareil_totp_non_confirme(utilisateur):
    appareil = TOTPDevice.objects.filter(user=utilisateur, confirmed=False).first()
    return appareil or TOTPDevice.objects.create(user=utilisateur, name="MatriX", confirmed=False)


@login_required
@ratelimit(key="user", rate="10/m", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def configurer_2fa(request):
    if request.user.is_verified():
        return redirect("accueil")
    if TOTPDevice.objects.filter(user=request.user, confirmed=True).exists():
        return redirect("verifier_2fa")
    appareil = _appareil_totp_non_confirme(request.user)
    provisioning_uri = appareil.config_url
    secret = parse_qs(urlparse(provisioning_uri).query).get("secret", [""])[0]
    form = CodeTOTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not appareil.verify_token(form.cleaned_data["code"]):
            form.add_error(
                "code", "Code incorrect ou expiré. Vérifiez l'heure de votre appareil et réessayez."
            )
        else:
            appareil.confirmed = True
            appareil.save(update_fields=["confirmed"])
            codes_secours = [StaticToken.random_token().upper() for _ in range(10)]
            secours = StaticDevice.objects.create(user=request.user, name="Codes de secours MatriX")
            StaticToken.objects.bulk_create(
                [StaticToken(device=secours, token=code.lower()) for code in codes_secours]
            )
            otp_login(request, appareil)
            enregistrer_evenement(
                "2FA_ACTIVE", utilisateur=request.user, adresse_ip=request.META.get("REMOTE_ADDR")
            )
            return render(request, "comptes/2fa_codes_secours.html", {"codes": codes_secours})
    return render(
        request,
        "comptes/2fa_configurer.html",
        {"form": form, "secret": secret, "provisioning_uri": provisioning_uri},
    )


@login_required
@ratelimit(key="user", rate="10/m", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def verifier_2fa(request):
    if request.user.is_verified():
        return redirect("accueil")
    if not TOTPDevice.objects.filter(user=request.user, confirmed=True).exists():
        return redirect("configurer_2fa")
    form = CodeTOTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        code = form.cleaned_data["code"]
        appareils = TOTPDevice.objects.filter(user=request.user, confirmed=True)
        appareil_valide = next((device for device in appareils if device.verify_token(code)), None)
        if appareil_valide is None:
            secours = StaticDevice.objects.filter(user=request.user).first()
            if secours and secours.verify_token(code.lower()):
                appareil_valide = secours
        if appareil_valide is None:
            enregistrer_evenement(
                "2FA_ECHOUEE", utilisateur=request.user, adresse_ip=request.META.get("REMOTE_ADDR")
            )
            form.add_error("code", "Code invalide ou déjà utilisé. Vérifiez le code et réessayez.")
        else:
            otp_login(request, appareil_valide)
            enregistrer_evenement(
                "2FA_REUSSIE", utilisateur=request.user, adresse_ip=request.META.get("REMOTE_ADDR")
            )
            destination = request.GET.get("next", "")
            if not url_has_allowed_host_and_scheme(
                destination, {request.get_host()}, require_https=request.is_secure()
            ):
                destination = "accueil"
            return redirect(destination)
    return render(request, "comptes/2fa_verifier.html", {"form": form})


@login_required
@admin_technique_requis
def liste_comptes(request):
    return render(request, "comptes/liste.html", {"utilisateurs": Utilisateur.objects.all()})


@login_required
@admin_technique_requis
@ratelimit(key="user", rate="20/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def creer_compte(request):
    form = CreationUtilisateurForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        enregistrer_evenement(
            "COMPTE_CREE",
            utilisateur=request.user,
            type_objet="Utilisateur",
            identifiant_objet=utilisateur.pk,
            details={"profil": utilisateur.profil},
            adresse_ip=request.META.get("REMOTE_ADDR"),
        )
        messages.success(
            request, "Compte créé. L'utilisateur devra changer son mot de passe à la première connexion."
        )
        return redirect("liste_comptes")
    return render(request, "comptes/formulaire.html", {"form": form, "titre": "Créer un compte"})


@login_required
@admin_technique_requis
@ratelimit(key="user", rate="20/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def reinitialiser_mot_de_passe(request, utilisateur_id: int):
    utilisateur = get_object_or_404(Utilisateur, pk=utilisateur_id)
    form = ReinitialisationMotDePasseForm(request.POST or None, utilisateur=utilisateur)
    if request.method == "POST" and form.is_valid():
        utilisateur.set_password(form.cleaned_data["mot_de_passe"])
        utilisateur.doit_changer_mdp = True
        utilisateur.save(update_fields=["password", "doit_changer_mdp"])
        enregistrer_evenement(
            "MOT_DE_PASSE_REINITIALISE",
            utilisateur=request.user,
            type_objet="Utilisateur",
            identifiant_objet=utilisateur.pk,
            adresse_ip=request.META.get("REMOTE_ADDR"),
        )
        messages.success(
            request, "Mot de passe réinitialisé. L'utilisateur devra le changer à sa prochaine connexion."
        )
        return redirect("liste_comptes")
    return render(request, "comptes/reinitialiser.html", {"utilisateur": utilisateur, "form": form})


@login_required
@admin_technique_requis
@ratelimit(key="user", rate="20/h", method="POST", block=True)
@require_http_methods(["GET", "POST"])
def changer_statut_compte(request, utilisateur_id: int):
    utilisateur = get_object_or_404(Utilisateur, pk=utilisateur_id)
    if request.method == "GET":
        return render(request, "comptes/confirmer_statut.html", {"utilisateur": utilisateur})
    if utilisateur.pk == request.user.pk:
        messages.error(request, "Vous ne pouvez pas désactiver votre propre compte.")
        return redirect("liste_comptes")
    if utilisateur.is_active and (utilisateur.est_admin_technique or utilisateur.is_superuser):
        admins_actifs = (
            Utilisateur.objects.filter(is_active=True)
            .filter(Q(est_admin_technique=True) | Q(is_superuser=True))
            .count()
        )
        if admins_actifs <= 1:
            messages.error(request, "Conservez au moins un compte administrateur technique actif.")
            return redirect("liste_comptes")
    utilisateur.is_active = not utilisateur.is_active
    utilisateur.save(update_fields=["is_active"])
    action = "COMPTE_ACTIVE" if utilisateur.is_active else "COMPTE_DESACTIVE"
    enregistrer_evenement(
        action,
        utilisateur=request.user,
        type_objet="Utilisateur",
        identifiant_objet=utilisateur.pk,
        adresse_ip=request.META.get("REMOTE_ADDR"),
    )
    return redirect("liste_comptes")
