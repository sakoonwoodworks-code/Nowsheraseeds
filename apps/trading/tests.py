import datetime
import io
from decimal import Decimal

import openpyxl
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.trading.models import TradingGatePass, TradingPurchaseInvoice, TradingSalesInvoice


User = get_user_model()


class TradingReportsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='trader_admin',
            password='password123',
            can_access_trading=True,
            is_superuser=True,
        )
        self.client.force_login(self.user)

        # Sales invoices (2 buyers)
        self.sale_1 = TradingSalesInvoice.objects.create(
            date=datetime.date(2026, 11, 1),
            customer_name='Tariq & Sons',
            phone='0300-1111111',
            crop_name='Wheat',
            crop_weight=Decimal('800.00'),
            rate_per_40kg=Decimal('4000.00'),  # total = 80,000
            paid_amount=Decimal('50000.00'),
        )
        self.sale_2 = TradingSalesInvoice.objects.create(
            date=datetime.date(2026, 11, 10),
            customer_name='Tariq & Sons',
            phone='0300-1111111',
            crop_name='Maize',
            crop_weight=Decimal('400.00'),
            rate_per_40kg=Decimal('3000.00'),  # total = 30,000
            paid_amount=Decimal('30000.00'),
        )
        self.sale_other = TradingSalesInvoice.objects.create(
            date=datetime.date(2026, 11, 15),
            customer_name='Al-Madina Seeds',
            phone='0300-2222222',
            crop_name='Rice',
            crop_weight=Decimal('1000.00'),
            rate_per_40kg=Decimal('5000.00'),  # total = 125,000
            paid_amount=Decimal('0.00'),
        )

        # Purchase invoices (2 suppliers)
        self.pur_1 = TradingPurchaseInvoice.objects.create(
            date=datetime.date(2026, 11, 2),
            supplier_name='Haji Aslam Farm',
            phone='0300-3333333',
            crop_name='Wheat',
            crop_weight=Decimal('1200.00'),
            rate_per_40kg=Decimal('3600.00'),  # total = 108,000
            paid_amount=Decimal('40000.00'),
        )
        self.pur_other = TradingPurchaseInvoice.objects.create(
            date=datetime.date(2026, 11, 20),
            supplier_name='Green Valley Growers',
            phone='0300-4444444',
            crop_name='Canola',
            crop_weight=Decimal('400.00'),
            rate_per_40kg=Decimal('6000.00'),  # total = 60,000
            paid_amount=Decimal('60000.00'),
        )

        # Gate passes (Inward & Outward)
        self.gp_in = TradingGatePass.objects.create(
            pass_type='Inward',
            date=datetime.date(2026, 11, 2),
            vehicle_no='LES-1001',
            driver_name='Akram',
            party_name='Haji Aslam Farm',
            seed_item='Wheat Raw',
            bags_qty=24,
            gross_weight=Decimal('1500.00'),
            tare_weight=Decimal('300.00'),  # net = 1200.00
            status='Completed',
        )
        self.gp_out = TradingGatePass.objects.create(
            pass_type='Outward',
            date=datetime.date(2026, 11, 10),
            vehicle_no='KHI-2002',
            driver_name='Bilal',
            party_name='Tariq & Sons',
            seed_item='Wheat & Maize',
            bags_qty=24,
            gross_weight=Decimal('1600.00'),
            tare_weight=Decimal('400.00'),  # net = 1200.00
            status='Completed',
        )

    def test_reports_page_renders_all_three_sections(self):
        url = reverse('trading:reports')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Trading Sales Report')
        self.assertContains(resp, 'Trading Purchase Report')
        self.assertContains(resp, 'Trading Gate Pass Report')
        self.assertContains(resp, self.sale_1.invoice_number)
        self.assertContains(resp, self.pur_1.invoice_number)
        self.assertContains(resp, self.gp_in.pass_number)
        self.assertContains(resp, self.gp_out.pass_number)

        # Overall totals
        self.assertEqual(resp.context['sales_summary']['total_amount'], Decimal('235000.00'))
        self.assertEqual(resp.context['purchase_summary']['total_amount'], Decimal('168000.00'))
        self.assertEqual(resp.context['gatepass_summary']['count'], 2)

    def test_individual_buyer_ledger_filter_and_totals(self):
        url = reverse('trading:reports')
        resp = self.client.get(url, {'party': 'Tariq & Sons', 'party_type': 'buyer'})
        self.assertEqual(resp.status_code, 200)

        # Only Tariq & Sons sales & gate passes should appear
        self.assertEqual(resp.context['sales_summary']['count'], 2)
        self.assertEqual(resp.context['sales_summary']['total_amount'], Decimal('110000.00'))
        self.assertEqual(resp.context['sales_summary']['paid_amount'], Decimal('80000.00'))
        self.assertEqual(resp.context['sales_summary']['balance_amount'], Decimal('30000.00'))

        self.assertEqual(resp.context['purchase_summary']['count'], 0)
        self.assertEqual(resp.context['gatepass_summary']['count'], 1)
        self.assertEqual(resp.context['gate_passes'][0].pass_number, self.gp_out.pass_number)

        # Ledger totals for buyer
        lt = resp.context['ledger_totals']
        self.assertEqual(lt['mode'], 'buyer')
        self.assertEqual(lt['total_amount'], Decimal('110000.00'))
        self.assertEqual(lt['total_paid'], Decimal('80000.00'))
        self.assertEqual(lt['total_balance'], Decimal('30000.00'))

    def test_individual_supplier_ledger_filter_and_totals(self):
        url = reverse('trading:reports')
        resp = self.client.get(url, {'party': 'Haji Aslam Farm', 'party_type': 'supplier'})
        self.assertEqual(resp.status_code, 200)

        self.assertEqual(resp.context['sales_summary']['count'], 0)
        self.assertEqual(resp.context['purchase_summary']['count'], 1)
        self.assertEqual(resp.context['purchase_summary']['total_amount'], Decimal('108000.00'))
        self.assertEqual(resp.context['purchase_summary']['paid_amount'], Decimal('40000.00'))
        self.assertEqual(resp.context['purchase_summary']['balance_amount'], Decimal('68000.00'))
        self.assertEqual(resp.context['gatepass_summary']['count'], 1)

        lt = resp.context['ledger_totals']
        self.assertEqual(lt['mode'], 'supplier')
        self.assertEqual(lt['total_amount'], Decimal('108000.00'))
        self.assertEqual(lt['total_paid'], Decimal('40000.00'))
        self.assertEqual(lt['total_balance'], Decimal('68000.00'))

    def test_date_and_status_filters(self):
        url = reverse('trading:reports')
        resp = self.client.get(url, {
            'date_from': '2026-11-05',
            'date_to': '2026-11-16',
            'status': 'Unpaid',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['sales_summary']['count'], 1)
        self.assertEqual(resp.context['sales_invoices'][0].customer_name, 'Al-Madina Seeds')
        self.assertEqual(resp.context['purchase_summary']['count'], 0)

    def test_filtered_excel_export_contains_only_filtered_records_and_totals(self):
        url = reverse('trading:reports')
        resp = self.client.get(url, {
            'party': 'Tariq & Sons',
            'party_type': 'buyer',
            'export': 'excel',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn(
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            resp['Content-Type'],
        )

        wb = openpyxl.load_workbook(io.BytesIO(resp.content))
        self.assertIn('Party Ledger', wb.sheetnames)
        self.assertIn('Sales Report', wb.sheetnames)
        self.assertIn('Gate Pass Report', wb.sheetnames)

        sales_ws = wb['Sales Report']
        sheet_values = [[cell.value for cell in row] for row in sales_ws.iter_rows()]
        flat_text = ' '.join(str(v) for row in sheet_values for v in row if v is not None)
        self.assertIn('Tariq & Sons', flat_text)
        self.assertNotIn('Al-Madina Seeds', flat_text)
        # Total row check (80000 + 30000 = 110000)
        last_row = sheet_values[-1]
        self.assertEqual(last_row[0], 'TOTAL')
        self.assertEqual(last_row[7], 110000.0)
        self.assertEqual(last_row[8], 80000.0)
        self.assertEqual(last_row[9], 30000.0)

    def test_filtered_pdf_export_all_and_sections(self):
        url = reverse('trading:reports')
        for params in [
            {'export': 'pdf'},
            {'party': 'Tariq & Sons', 'party_type': 'buyer', 'export': 'pdf'},
            {'party': 'Haji Aslam Farm', 'party_type': 'supplier', 'report_type': 'ledger', 'export': 'pdf'},
            {'report_type': 'sales', 'export': 'pdf'},
            {'report_type': 'purchase', 'export': 'pdf'},
            {'report_type': 'gatepass', 'pass_type': 'Outward', 'export': 'pdf'},
        ]:
            resp = self.client.get(url, params)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp['Content-Type'], 'application/pdf')
            self.assertTrue(resp.content.startswith(b'%PDF-'))
