import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from .views import _monthly_purchase_type_breakdown


def make_allocation(quantity, unit_price, purchase_type, procurement_id=1):
    procurement = None
    if purchase_type:
        procurement = SimpleNamespace(
            id=procurement_id,
            purchase_type=purchase_type,
            event_name='College Annual Day' if purchase_type == 'SPECIAL_EVENT' else '',
            purchase_date=date(2026, 12, 1),
            vendor=SimpleNamespace(name='Local Vendor'),
            purchase_request=SimpleNamespace(
                event_name='Annual Day',
                pr_reference='PR-001',
            ),
        )
    stock_batch = SimpleNamespace(unit_price=Decimal(unit_price), procurement=procurement)
    return SimpleNamespace(
        quantity_allocated=Decimal(quantity),
        stock_batch=stock_batch,
    )


def make_mr_item(total_cost, allocations):
    return SimpleNamespace(
        consumption_total_cost=Decimal(total_cost),
        batch_allocations=SimpleNamespace(all=lambda: allocations),
    )


class MonthlyConsumptionPurchaseTypeTests(unittest.TestCase):
    def test_splits_cost_by_regular_and_special_event_purchase_type(self):
        mr_item = make_mr_item('18.00', [
            make_allocation('2', '3.00', 'REGULAR'),
            make_allocation('1.5', '8.00', 'SPECIAL_EVENT'),
        ])

        costs, details = _monthly_purchase_type_breakdown(mr_item)

        self.assertEqual(costs, {
            'REGULAR': Decimal('6.00'),
            'SPECIAL_EVENT': Decimal('12.00'),
            'UNCLASSIFIED': Decimal('0.00'),
        })
        self.assertEqual(details, {
            1: {
                'event_name': 'College Annual Day',
                'vendor_name': 'Local Vendor',
                'purchase_date': '2026-12-01',
                'purchase_reference': 'PR-001',
                'quantity': Decimal('1.5'),
                'amount': Decimal('12.00'),
            }
        })

    def test_keeps_missing_purchase_type_cost_unclassified(self):
        mr_item = make_mr_item('10.00', [
            make_allocation('1', '6.00', 'REGULAR'),
            make_allocation('1', '2.00', None),
        ])

        costs, details = _monthly_purchase_type_breakdown(mr_item)

        self.assertEqual(costs, {
            'REGULAR': Decimal('6.00'),
            'SPECIAL_EVENT': Decimal('0'),
            'UNCLASSIFIED': Decimal('4.00'),
        })
        self.assertEqual(details, {})

    def test_keeps_cost_unclassified_when_no_batch_allocations_exist(self):
        mr_item = make_mr_item('7.25', [])

        costs, details = _monthly_purchase_type_breakdown(mr_item)

        self.assertEqual(costs, {
            'REGULAR': Decimal('0'),
            'SPECIAL_EVENT': Decimal('0'),
            'UNCLASSIFIED': Decimal('7.25'),
        })
        self.assertEqual(details, {})

    def test_keeps_cost_unclassified_when_allocations_exceed_recorded_total(self):
        mr_item = make_mr_item('5.00', [
            make_allocation('2', '3.00', 'REGULAR'),
        ])

        costs, details = _monthly_purchase_type_breakdown(mr_item)

        self.assertEqual(costs, {
            'REGULAR': Decimal('0'),
            'SPECIAL_EVENT': Decimal('0'),
            'UNCLASSIFIED': Decimal('5.00'),
        })
        self.assertEqual(details, {})


if __name__ == '__main__':
    unittest.main()
