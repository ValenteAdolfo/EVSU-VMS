from django.core.management.base import BaseCommand

from accounts.roles import ensure_roles


class Command(BaseCommand):
    help = "Create the Admin / Encoder / Viewer role groups and assign their default privileges."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Overwrite any customised Encoder/Viewer privileges with the defaults.")

    def handle(self, *args, **opts):
        ensure_roles(reset=opts["reset"])
        self.stdout.write(self.style.SUCCESS("Roles ready."))
