from django.core.management.base import BaseCommand

from tracking import alerts


class Command(BaseCommand):
    help = "Creates low-stock notifications that are due. Run it once or twice a day; running it more often is harmless."

    def handle(self, *args, **options):
        created = alerts.check_all()                    # the same function the tests use
        self.stdout.write(self.style.SUCCESS(f"Created {created} low-stock notification(s)."))