"""Interface d'extension pour les paiements; aucun numéro de carte n'est stocké."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ResultatPaiement:
    accepte: bool
    reference: str
    message: str = ""


class PasserellePaiement(Protocol):
    def initier(self, *, montant: Decimal, moyen: str, reference: str = "") -> ResultatPaiement: ...


class PasserelleSimulee:
    """Simule une autorisation pour Mobile Money et carte, sans service externe."""

    def initier(self, *, montant: Decimal, moyen: str, reference: str = "") -> ResultatPaiement:
        if montant <= 0:
            return ResultatPaiement(False, "", "Montant invalide.")
        if moyen not in {"MOBILE_MONEY", "CARTE"}:
            return ResultatPaiement(True, reference)
        return ResultatPaiement(True, reference or f"SIM-{moyen}-{montant}")
