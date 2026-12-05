from decimal import Decimal
from django.db import migrations


def complete_mr_20261123_0007(apps, schema_editor):
    MaterialRequest = apps.get_model("core", "MaterialRequest")
    MaterialRequestItem = apps.get_model("core", "MaterialRequestItem")
    Inventory = apps.get_model("core", "Inventory")
    Department = apps.get_model("core", "Department")

    mr = MaterialRequest.objects.filter(mr_number="MR-20261123-0007").first()
    if not mr or mr.status != "REJECTED":
        return

    issued_items = list(
        MaterialRequestItem.objects.filter(
            material_request=mr, quantity_issued__gt=0
        ).select_related("item")
    )
    if not issued_items:
        return

    kitchen_dept = Department.objects.filter(code="kitchen").first()
    if not kitchen_dept:
        return

    # Remove the 45 unissued items so only the 3 issued items remain on this MR
    MaterialRequestItem.objects.filter(
        material_request=mr, quantity_issued__lte=0
    ).delete()

    # Clear the issued quantities from Kitchen inventory (just like confirm_reconcile)
    for mr_item in issued_items:
        kitchen_inv, _ = Inventory.objects.get_or_create(
            item=mr_item.item,
            department=kitchen_dept,
            defaults={
                "current_quantity": Decimal("0.000"),
                "inventory_value": Decimal("0.00"),
                "average_price": Decimal("0.00"),
            },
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

    mr.status = "COMPLETED"
    if not mr.kitchen_accepted_at:
        mr.kitchen_accepted_at = mr.action_at
    if not mr.kitchen_accepted_by_id:
        mr.kitchen_accepted_by_id = mr.action_by_id
    mr.save()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0072_vendorreturnitem_batch"),
    ]

    operations = [
        migrations.RunPython(complete_mr_20261123_0007, migrations.RunPython.noop),
    ]
