from django.core.management.base import BaseCommand, CommandError

from apps.journal.services import verifier_chaine


class Command(BaseCommand):
    help = "Vérifie les empreintes chaînées du journal d'audit."

    def handle(self, *args, **options):
        valide, identifiant = verifier_chaine()
        if not valide:
            raise CommandError(f"Chaîne d'audit altérée à l'entrée {identifiant}.")
        self.stdout.write(self.style.SUCCESS("Chaîne d'audit valide."))
