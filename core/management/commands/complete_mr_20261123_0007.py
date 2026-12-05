from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Department, Inventory, MaterialRequest


class Command(BaseCommand):
    help = (
        "Marks the 3 issued items on MR-20261123-0007 (total ₹47,029.92) as COMPLETED "
        "so they are counted in Total Expenditure, removes the 45 unissued items, and "
        "clears the issued quantities from Kitchen inventory."
    )

    def handle(self, *args, **options):
        mr_number = "MR-20261123-0007"
        with transaction.atomic():
            try:
                mr = MaterialRequest.objects.select_for_update().get(mr_number=mr_number)
            except MaterialRequest.DoesNotExist:
                self.stderr.write(self.style.ERROR(f"{mr_number} not found."))
                return

            if mr.status == "COMPLETED":
                self.stdout.write(self.style.SUCCESS(f"{mr_number} is already COMPLETED. Nothing to do."))
                return

            if mr.status != "REJECTED":
                self.stderr.write(
                    self.style.ERROR(f"Expected {mr_number} to be REJECTED, found '{mr.status}'. Aborting.")
                )
                return

            issued_items = list(mr.items.filter(quantity_issued__gt=0).select_related("item"))
            if not issued_items:
                self.stderr.write(self.style.ERROR(f"No issued items found on {mr_number}. Aborting."))
                return

            kitchen_dept = Department.objects.get(code="kitchen")

            # Remove unissued items so only the 3 actually issued items remain on the MR
            deleted_count, _ = mr.items.filter(quantity_issued__lte=0).delete()

            total_cost = Decimal("0.00")
            for mr_item in issued_items:
                kitchen_inv, _ = Inventory.objects.get_or_create(
                    item=mr_item.item,
                    department=kitchen_dept,
                )
                kitchen_inv.current_quantity -= mr_item.quantity_issued
                kitchen_inv.inventory_value -= mr_item.consumption_total_cost
                if kitchen_inv.current_quantity <= 0:
                    kitchen_inv.current_quantity = max(Decimal("0.000"), kitchen_inv.current_quantity)
                    kitchen_inv.inventory_value = max(Decimal("0.00"), kitchen_inv.inventory_value)
                    kitchen_inv.average_price = Decimal("0.00")
                else:
                    kitchen_inv.average_price = (
                        kitchen_inv.inventory_value / kitchen_inv.current_quantity
                    ).quantize(Decimal("0.00"))
                kitchen_inv.save()

                total_cost += mr_item.consumption_total_cost or Decimal("0.00")
                self.stdout.write(
                    f"  - {mr_item.item.name}: {mr_item.quantity_issued} {mr_item.unit} = ₹{mr_item.consumption_total_cost}"
                )

            mr.status = "COMPLETED"
            if not mr.kitchen_accepted_at:
                mr.kitchen_accepted_at = mr.action_at
            if not mr.kitchen_accepted_by:
                mr.kitchen_accepted_by = mr.action_by
            mr.save()

            self.stdout.write(
                self.style.SUCCESS(
                    f"Done: {mr_number} marked COMPLETED ({len(issued_items)} items, "
                    f"removed {deleted_count} unissued rows). Total Expenditure added: ₹{total_cost}"
                )
            )
