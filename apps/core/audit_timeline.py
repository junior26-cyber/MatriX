"""Construction en lecture seule des timelines d'audit (Qui, Quoi, Quand, Motif)."""

from apps.journal.models import JournalAudit
from apps.validations.models import DemandeValidation, StatutDemande

from .templatetags.matrix_ui import AUDIT_LABELS


def construire_timeline_audit(*, type_objet: str, objet_id, extra_ids: list[str] | None = None):
    """Agrège chronologiquement les entrées d'audit et demandes de validation existantes."""
    identifiants = [str(objet_id)]
    if extra_ids:
        identifiants.extend(str(item) for item in extra_ids if item)

    events = []
    audit_qs = (
        JournalAudit.objects.filter(type_objet=type_objet, identifiant_objet__in=identifiants)
        .select_related("utilisateur")
        .order_by("-date_heure")[:20]
    )
    for entry in audit_qs:
        qui = (
            entry.utilisateur.nom_complet
            if entry.utilisateur and entry.utilisateur.nom_complet
            else (entry.identifiant_utilisateur or "Système")
        )
        motif = ""
        if isinstance(entry.details, dict):
            motif = entry.details.get("motif") or entry.details.get("numero") or ""
        events.append(
            {
                "qui": qui,
                "profil": entry.utilisateur.get_profil_display() if entry.utilisateur else "Système",
                "quoi": AUDIT_LABELS.get(entry.action, entry.action.replace("_", " ").capitalize()),
                "quand": entry.date_heure,
                "motif": motif,
                "variant": "info",
            }
        )

    demandes = (
        DemandeValidation.objects.filter(objet_id__in=identifiants)
        .select_related("demandeur", "decideur")
        .order_by("-date_creation")[:10]
    )
    for demande in demandes:
        events.append(
            {
                "qui": demande.demandeur.nom_complet or demande.demandeur.identifiant,
                "profil": demande.demandeur.get_profil_display(),
                "quoi": f"Demande · {demande.get_type_demande_display()}",
                "quand": demande.date_creation,
                "motif": demande.motif,
                "variant": "warning",
            }
        )
        if demande.date_decision and demande.decideur:
            accepted = demande.statut == StatutDemande.ACCEPTEE
            events.append(
                {
                    "qui": demande.decideur.nom_complet or demande.decideur.identifiant,
                    "profil": demande.decideur.get_profil_display(),
                    "quoi": f"{'Validée' if accepted else 'Rejetée'} · {demande.get_type_demande_display()}",
                    "quand": demande.date_decision,
                    "motif": demande.motif_decision,
                    "variant": "success" if accepted else "danger",
                }
            )

    events.sort(key=lambda item: item["quand"], reverse=True)
    return events
