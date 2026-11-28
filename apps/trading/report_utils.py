import io
import os
from decimal import Decimal
from xml.sax.saxutils import escape

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from django.db.models import Q
from django.http import HttpResponse
from django.urls import reverse
from django.utils.dateparse import parse_date
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.settings_app.models import CompanyProfile
from .models import TradingGatePass, TradingPurchaseInvoice, TradingSalesInvoice


VALID_REPORT_TYPES = ('all', 'sales', 'purchase', 'gatepass', 'ledger')
VALID_PARTY_TYPES = ('', 'buyer', 'supplier')


def _clean_party_list(names):
    """Return sorted unique non-empty party names (case-insensitive deduplication)."""
    seen = {}
    for raw in names:
        if not raw:
            continue
        cleaned = raw.strip()
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen[key] = cleaned
    return sorted(seen.values(), key=lambda s: s.lower())


def _match_party_q(field_name, party_name):
    """Case-insensitive exact match tolerant of surrounding whitespace."""
    cleaned = party_name.strip()
    return Q(**{f'{field_name}__iexact': cleaned}) | Q(**{f'{field_name}__iexact': party_name})


def get_trading_report_context(request):
    """
    Build filtered querysets, summaries, party options, and individual/grouped
    buyer & supplier ledger data for the Trading Reports section.
    """
    report_type = request.GET.get('report_type', 'all').strip().lower()
    if report_type not in VALID_REPORT_TYPES:
        report_type = 'all'

    party_type = request.GET.get('party_type', '').strip().lower()
    if party_type not in VALID_PARTY_TYPES:
        party_type = ''

    party = request.GET.get('party', '').strip()
    date_from = request.GET.get('date_from', '').strip()
    date_to = request.GET.get('date_to', '').strip()
    status = request.GET.get('status', '').strip()
    pass_type = request.GET.get('pass_type', '').strip()
    q = request.GET.get('q', '').strip()

    parsed_from = parse_date(date_from) if date_from else None
    parsed_to = parse_date(date_to) if date_to else None

    # Distinct parties for filter dropdown
    raw_buyers = list(
        TradingSalesInvoice.objects.exclude(customer_name__isnull=True)
        .exclude(customer_name='')
        .values_list('customer_name', flat=True)
    )
    raw_suppliers = list(
        TradingPurchaseInvoice.objects.exclude(supplier_name__isnull=True)
        .exclude(supplier_name='')
        .values_list('supplier_name', flat=True)
    )
    raw_gp_parties = list(
        TradingGatePass.objects.exclude(party_name__isnull=True)
        .exclude(party_name='')
        .values_list('party_name', flat=True)
    )

    buyer_names = _clean_party_list(raw_buyers)
    supplier_names = _clean_party_list(raw_suppliers)
    buyer_keys = {b.lower() for b in buyer_names}
    supplier_keys = {s.lower() for s in supplier_names}

    party_map = {}
    for name in buyer_names + supplier_names + _clean_party_list(raw_gp_parties):
        key = name.lower()
        if key not in party_map:
            is_buyer = key in buyer_keys
            is_supplier = key in supplier_keys
            roles = []
            if is_buyer:
                roles.append('Buyer')
            if is_supplier:
                roles.append('Supplier')
            if not roles:
                roles.append('Gate Pass')
            party_map[key] = {
                'name': name,
                'is_buyer': is_buyer,
                'is_supplier': is_supplier,
                'role_label': ' & '.join(roles),
            }
    party_options = sorted(party_map.values(), key=lambda p: p['name'].lower())

    # 1. Sales Invoices Queryset
    if party_type == 'supplier':
        sales_qs = TradingSalesInvoice.objects.none()
    else:
        sales_qs = TradingSalesInvoice.objects.all()
        if party:
            sales_qs = sales_qs.filter(_match_party_q('customer_name', party))
        if parsed_from:
            sales_qs = sales_qs.filter(date__gte=parsed_from)
        if parsed_to:
            sales_qs = sales_qs.filter(date__lte=parsed_to)
        if status:
            sales_qs = sales_qs.filter(payment_status=status)
        if q:
            sales_qs = sales_qs.filter(
                Q(invoice_number__icontains=q)
                | Q(customer_name__icontains=q)
                | Q(phone__icontains=q)
                | Q(crop_name__icontains=q)
                | Q(remarks__icontains=q)
            )
        sales_qs = sales_qs.order_by('-date', '-id')

    # 2. Purchase Invoices Queryset
    if party_type == 'buyer':
        purchases_qs = TradingPurchaseInvoice.objects.none()
    else:
        purchases_qs = TradingPurchaseInvoice.objects.all()
        if party:
            purchases_qs = purchases_qs.filter(_match_party_q('supplier_name', party))
        if parsed_from:
            purchases_qs = purchases_qs.filter(date__gte=parsed_from)
        if parsed_to:
            purchases_qs = purchases_qs.filter(date__lte=parsed_to)
        if status:
            purchases_qs = purchases_qs.filter(payment_status=status)
        if q:
            purchases_qs = purchases_qs.filter(
                Q(invoice_number__icontains=q)
                | Q(supplier_name__icontains=q)
                | Q(phone__icontains=q)
                | Q(crop_name__icontains=q)
                | Q(remarks__icontains=q)
            )
        purchases_qs = purchases_qs.order_by('-date', '-id')

    # 3. Gate Passes Queryset
    gatepasses_qs = TradingGatePass.objects.all()
    if party:
        gatepasses_qs = gatepasses_qs.filter(_match_party_q('party_name', party))
    elif party_type == 'buyer':
        if raw_buyers:
            buyer_filter = Q()
            for b in buyer_names:
                buyer_filter |= _match_party_q('party_name', b)
            gatepasses_qs = gatepasses_qs.filter(buyer_filter)
        else:
            gatepasses_qs = gatepasses_qs.none()
    elif party_type == 'supplier':
        if raw_suppliers:
            supplier_filter = Q()
            for s in supplier_names:
                supplier_filter |= _match_party_q('party_name', s)
            gatepasses_qs = gatepasses_qs.filter(supplier_filter)
        else:
            gatepasses_qs = gatepasses_qs.none()

    if parsed_from:
        gatepasses_qs = gatepasses_qs.filter(date__gte=parsed_from)
    if parsed_to:
        gatepasses_qs = gatepasses_qs.filter(date__lte=parsed_to)
    if pass_type:
        gatepasses_qs = gatepasses_qs.filter(pass_type=pass_type)
    if q:
        gatepasses_qs = gatepasses_qs.filter(
            Q(pass_number__icontains=q)
            | Q(vehicle_no__icontains=q)
            | Q(driver_name__icontains=q)
            | Q(party_name__icontains=q)
            | Q(seed_item__icontains=q)
            | Q(remarks__icontains=q)
        )
    gatepasses_qs = gatepasses_qs.order_by('-date', '-id')

    sales_list = list(sales_qs)
    purchases_list = list(purchases_qs)
    gatepasses_list = list(gatepasses_qs)

    # Summaries
    sales_summary = {
        'count': len(sales_list),
        'total_weight': sum((Decimal(str(s.crop_weight or 0)) for s in sales_list), Decimal('0.00')),
        'total_amount': sum((Decimal(str(s.total_amount or 0)) for s in sales_list), Decimal('0.00')),
        'paid_amount': sum((Decimal(str(s.paid_amount or 0)) for s in sales_list), Decimal('0.00')),
        'balance_amount': sum((Decimal(str(s.balance_amount or 0)) for s in sales_list), Decimal('0.00')),
    }

    purchase_summary = {
        'count': len(purchases_list),
        'total_weight': sum((Decimal(str(p.crop_weight or 0)) for p in purchases_list), Decimal('0.00')),
        'total_amount': sum((Decimal(str(p.total_amount or 0)) for p in purchases_list), Decimal('0.00')),
        'paid_amount': sum((Decimal(str(p.paid_amount or 0)) for p in purchases_list), Decimal('0.00')),
        'balance_amount': sum((Decimal(str(p.balance_amount or 0)) for p in purchases_list), Decimal('0.00')),
    }

    gatepass_summary = {
        'count': len(gatepasses_list),
        'inward_count': sum(1 for g in gatepasses_list if g.pass_type == 'Inward'),
        'outward_count': sum(1 for g in gatepasses_list if g.pass_type == 'Outward'),
        'total_bags': sum((int(g.bags_qty or 0) for g in gatepasses_list), 0),
        'total_gross_weight': sum((Decimal(str(g.gross_weight or 0)) for g in gatepasses_list), Decimal('0.00')),
        'total_tare_weight': sum((Decimal(str(g.tare_weight or 0)) for g in gatepasses_list), Decimal('0.00')),
        'total_net_weight': sum((Decimal(str(g.net_weight or 0)) for g in gatepasses_list), Decimal('0.00')),
    }

    # Build Party-Wise Ledger Summary (grouped per buyer and per supplier)
    party_ledger_rows_map = {}

    for s in sales_list:
        p_name = (s.customer_name or '').strip() or 'Unknown Buyer'
        key = ('buyer', p_name.lower())
        if key not in party_ledger_rows_map:
            party_ledger_rows_map[key] = {
                'party_name': p_name,
                'role': 'Buyer',
                'party_type': 'buyer',
                'invoice_count': 0,
                'total_weight': Decimal('0.00'),
                'total_amount': Decimal('0.00'),
                'paid_amount': Decimal('0.00'),
                'balance_amount': Decimal('0.00'),
            }
        row = party_ledger_rows_map[key]
        row['invoice_count'] += 1
        row['total_weight'] += Decimal(str(s.crop_weight or 0))
        row['total_amount'] += Decimal(str(s.total_amount or 0))
        row['paid_amount'] += Decimal(str(s.paid_amount or 0))
        row['balance_amount'] += Decimal(str(s.balance_amount or 0))

    for p in purchases_list:
        p_name = (p.supplier_name or '').strip() or 'Unknown Supplier'
        key = ('supplier', p_name.lower())
        if key not in party_ledger_rows_map:
            party_ledger_rows_map[key] = {
                'party_name': p_name,
                'role': 'Supplier',
                'party_type': 'supplier',
                'invoice_count': 0,
                'total_weight': Decimal('0.00'),
                'total_amount': Decimal('0.00'),
                'paid_amount': Decimal('0.00'),
                'balance_amount': Decimal('0.00'),
            }
        row = party_ledger_rows_map[key]
        row['invoice_count'] += 1
        row['total_weight'] += Decimal(str(p.crop_weight or 0))
        row['total_amount'] += Decimal(str(p.total_amount or 0))
        row['paid_amount'] += Decimal(str(p.paid_amount or 0))
        row['balance_amount'] += Decimal(str(p.balance_amount or 0))

    party_ledger_summary = sorted(
        party_ledger_rows_map.values(),
        key=lambda r: (r['party_name'].lower(), r['role'])
    )

    party_ledger_summary_totals = {
        'invoice_count': sum(r['invoice_count'] for r in party_ledger_summary),
        'total_weight': sum((r['total_weight'] for r in party_ledger_summary), Decimal('0.00')),
        'total_amount': sum((r['total_amount'] for r in party_ledger_summary), Decimal('0.00')),
        'paid_amount': sum((r['paid_amount'] for r in party_ledger_summary), Decimal('0.00')),
        'balance_amount': sum((r['balance_amount'] for r in party_ledger_summary), Decimal('0.00')),
    }

    # Build Detailed Individual Ledger Statement (when a specific party or party_type is filtered, or ledger view)
    raw_ledger_items = []
    is_supplier_only_ledger = (
        party_type == 'supplier' or (bool(purchases_list) and not sales_list)
    )
    is_buyer_only_ledger = (
        party_type == 'buyer' or (bool(sales_list) and not purchases_list)
    )

    for s in sales_list:
        raw_ledger_items.append({
            'sort_date': s.date,
            'sort_seq': (s.id, 0),
            'date': s.date,
            'reference': s.invoice_number,
            'entry_type': 'Sales Invoice',
            'party_name': s.customer_name,
            'crop_name': s.crop_name or 'Agricultural Crop',
            'weight_kg': Decimal(str(s.crop_weight or 0)),
            'debit': Decimal(str(s.total_amount or 0)),
            'credit': Decimal('0.00'),
            'status': s.payment_status,
            'url': reverse('trading:sales_detail', args=[s.pk]),
        })
        if Decimal(str(s.paid_amount or 0)) > 0:
            raw_ledger_items.append({
                'sort_date': s.date,
                'sort_seq': (s.id, 1),
                'date': s.date,
                'reference': f"RCPT-{s.invoice_number}",
                'entry_type': 'Payment Received (Sale)',
                'party_name': s.customer_name,
                'crop_name': s.crop_name or 'Agricultural Crop',
                'weight_kg': Decimal('0.00'),
                'debit': Decimal('0.00'),
                'credit': Decimal(str(s.paid_amount or 0)),
                'status': s.payment_status,
                'url': reverse('trading:sales_detail', args=[s.pk]),
            })

    for p in purchases_list:
        raw_ledger_items.append({
            'sort_date': p.date,
            'sort_seq': (p.id, 0),
            'date': p.date,
            'reference': p.invoice_number,
            'entry_type': 'Purchase Invoice',
            'party_name': p.supplier_name,
            'crop_name': p.crop_name or 'Agricultural Crop',
            'weight_kg': Decimal(str(p.crop_weight or 0)),
            'debit': Decimal('0.00'),
            'credit': Decimal(str(p.total_amount or 0)),
            'status': p.payment_status,
            'url': reverse('trading:purchase_detail', args=[p.pk]),
        })
        if Decimal(str(p.paid_amount or 0)) > 0:
            raw_ledger_items.append({
                'sort_date': p.date,
                'sort_seq': (p.id, 1),
                'date': p.date,
                'reference': f"PAY-{p.invoice_number}",
                'entry_type': 'Payment Paid (Purchase)',
                'party_name': p.supplier_name,
                'crop_name': p.crop_name or 'Agricultural Crop',
                'weight_kg': Decimal('0.00'),
                'debit': Decimal(str(p.paid_amount or 0)),
                'credit': Decimal('0.00'),
                'status': p.payment_status,
                'url': reverse('trading:purchase_detail', args=[p.pk]),
            })

    raw_ledger_items.sort(key=lambda item: (item['sort_date'], item['sort_seq']))

    ledger_entries = []
    running_balance = Decimal('0.00')
    total_debit = Decimal('0.00')
    total_credit = Decimal('0.00')
    total_ledger_weight = Decimal('0.00')

    for item in raw_ledger_items:
        debit = item['debit']
        credit = item['credit']
        total_debit += debit
        total_credit += credit
        total_ledger_weight += item['weight_kg']

        if is_supplier_only_ledger and not is_buyer_only_ledger:
            # Supplier ledger convention: Credit (bill) increases payable, Debit (payment) reduces payable
            running_balance += (credit - debit)
        else:
            # Buyer / Combined ledger convention: Debit - Credit (+ve Receivable, -ve Payable)
            running_balance += (debit - credit)

        item['running_balance'] = running_balance
        item['running_balance_abs'] = abs(running_balance)
        ledger_entries.append(item)

    if is_supplier_only_ledger and not is_buyer_only_ledger:
        ledger_mode = 'supplier'
        ledger_total_amount = purchase_summary['total_amount']
        ledger_total_paid = purchase_summary['paid_amount']
        ledger_total_balance = purchase_summary['balance_amount']
        ledger_balance_label = 'Total Payable Balance'
    elif is_buyer_only_ledger and not is_supplier_only_ledger:
        ledger_mode = 'buyer'
        ledger_total_amount = sales_summary['total_amount']
        ledger_total_paid = sales_summary['paid_amount']
        ledger_total_balance = sales_summary['balance_amount']
        ledger_balance_label = 'Total Receivable Balance'
    else:
        ledger_mode = 'combined'
        ledger_total_amount = sales_summary['total_amount'] + purchase_summary['total_amount']
        ledger_total_paid = sales_summary['paid_amount'] + purchase_summary['paid_amount']
        ledger_total_balance = sales_summary['balance_amount'] - purchase_summary['balance_amount']
        if ledger_total_balance > 0:
            ledger_balance_label = 'Net Receivable Balance'
        elif ledger_total_balance < 0:
            ledger_balance_label = 'Net Payable Balance'
        else:
            ledger_balance_label = 'Net Settled Balance'

    ledger_totals = {
        'mode': ledger_mode,
        'total_amount': ledger_total_amount,
        'total_paid': ledger_total_paid,
        'total_balance': ledger_total_balance,
        'total_balance_abs': abs(ledger_total_balance),
        'balance_label': ledger_balance_label,
        'total_weight': total_ledger_weight,
        'total_debit': total_debit,
        'total_credit': total_credit,
        'final_running_balance': running_balance,
        'final_running_balance_abs': abs(running_balance),
        'entries_count': len(ledger_entries),
    }

    has_active_filters = any([
        party_type, party, date_from, date_to, status, pass_type, q, report_type != 'all'
    ])

    return {
        'report_type': report_type,
        'party_type': party_type,
        'party': party,
        'date_from': date_from,
        'date_to': date_to,
        'status': status,
        'pass_type': pass_type,
        'q': q,
        'has_active_filters': has_active_filters,
        'party_options': party_options,
        'buyer_names': buyer_names,
        'supplier_names': supplier_names,
        'sales_invoices': sales_list,
        'purchase_invoices': purchases_list,
        'gate_passes': gatepasses_list,
        'sales_summary': sales_summary,
        'purchase_summary': purchase_summary,
        'gatepass_summary': gatepass_summary,
        'party_ledger_summary': party_ledger_summary,
        'party_ledger_summary_totals': party_ledger_summary_totals,
        'ledger_entries': ledger_entries,
        'ledger_totals': ledger_totals,
    }


def _build_filter_subtitle(ctx):
    parts = []
    if ctx['party']:
        parts.append(f"Party: {ctx['party']}")
    if ctx['party_type']:
        label = 'Buyers Only' if ctx['party_type'] == 'buyer' else 'Suppliers Only'
        parts.append(f"Role: {label}")
    if ctx['date_from']:
        parts.append(f"From: {ctx['date_from']}")
    if ctx['date_to']:
        parts.append(f"To: {ctx['date_to']}")
    if ctx['status']:
        parts.append(f"Payment Status: {ctx['status']}")
    if ctx['pass_type']:
        parts.append(f"Gate Pass Type: {ctx['pass_type']}")
    if ctx['q']:
        parts.append(f"Search: {ctx['q']}")
    return " | ".join(parts) if parts else "All Records (No Filters Applied)"


def _style_excel_sheet(ws, title, subtitle, headers, rows, total_row=None):
    header_font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='0F172A', end_color='0F172A', fill_type='solid')
    title_font = Font(name='Calibri', size=14, bold=True, color='0F172A')
    subtitle_font = Font(name='Calibri', size=10, italic=True, color='475569')
    total_font = Font(name='Calibri', size=11, bold=True, color='0F172A')
    total_fill = PatternFill(start_color='E2E8F0', end_color='E2E8F0', fill_type='solid')
    thin_border = Border(
        left=Side(style='thin', color='CBD5E1'),
        right=Side(style='thin', color='CBD5E1'),
        top=Side(style='thin', color='CBD5E1'),
        bottom=Side(style='thin', color='CBD5E1'),
    )

    ws.append([title])
    ws['A1'].font = title_font
    ws.append([f"Filter: {subtitle}"])
    ws['A2'].font = subtitle_font
    ws.append([])

    header_row_idx = 4
    ws.append(headers)
    for col_num in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row_idx, column=col_num)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border

    for r in rows:
        ws.append(r)
        cur_row = ws.max_row
        for col_num in range(1, len(headers) + 1):
            ws.cell(row=cur_row, column=col_num).border = thin_border

    if total_row:
        ws.append(total_row)
        t_row = ws.max_row
        for col_num in range(1, len(headers) + 1):
            cell = ws.cell(row=t_row, column=col_num)
            cell.font = total_font
            cell.fill = total_fill
            cell.border = thin_border

    for col in ws.columns:
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        max_len = 12
        for cell in col:
            if cell.row >= header_row_idx:
                max_len = max(max_len, len(str(cell.value or '')))
        ws.column_dimensions[col_letter].width = min(max_len + 4, 42)


def _sales_excel_data(ctx):
    headers = [
        'Invoice #', 'Date', 'Buyer / Customer', 'Phone', 'Crop Particulars',
        'Weight (Kg)', 'Rate / 40 Kg (PKR)', 'Total Amount (PKR)',
        'Paid Amount (PKR)', 'Balance Amount (PKR)', 'Status'
    ]
    rows = [
        [
            s.invoice_number,
            str(s.date),
            s.customer_name,
            s.phone or '-',
            s.crop_name or 'Agricultural Crop',
            float(s.crop_weight or 0),
            float(s.rate_per_40kg or 0),
            float(s.total_amount or 0),
            float(s.paid_amount or 0),
            float(s.balance_amount or 0),
            s.payment_status,
        ]
        for s in ctx['sales_invoices']
    ]
    ss = ctx['sales_summary']
    total_row = [
        'TOTAL', f"{ss['count']} Invoices", '', '', '',
        float(ss['total_weight']), '',
        float(ss['total_amount']), float(ss['paid_amount']), float(ss['balance_amount']), ''
    ]
    return headers, rows, total_row


def _purchase_excel_data(ctx):
    headers = [
        'Invoice #', 'Date', 'Supplier / Grower', 'Phone', 'Crop Particulars',
        'Weight (Kg)', 'Rate / 40 Kg (PKR)', 'Total Amount (PKR)',
        'Paid Amount (PKR)', 'Balance Amount (PKR)', 'Status'
    ]
    rows = [
        [
            p.invoice_number,
            str(p.date),
            p.supplier_name,
            p.phone or '-',
            p.crop_name or 'Agricultural Crop',
            float(p.crop_weight or 0),
            float(p.rate_per_40kg or 0),
            float(p.total_amount or 0),
            float(p.paid_amount or 0),
            float(p.balance_amount or 0),
            p.payment_status,
        ]
        for p in ctx['purchase_invoices']
    ]
    ps = ctx['purchase_summary']
    total_row = [
        'TOTAL', f"{ps['count']} Invoices", '', '', '',
        float(ps['total_weight']), '',
        float(ps['total_amount']), float(ps['paid_amount']), float(ps['balance_amount']), ''
    ]
    return headers, rows, total_row


def _gatepass_excel_data(ctx):
    headers = [
        'Pass #', 'Type', 'Date', 'Vehicle / Truck #', 'Driver',
        'Party Name', 'Seed Variety / Lot', 'Bags',
        'Gross Weight (KG)', 'Tare Weight (KG)', 'Net Weight (KG)', 'Status'
    ]
    rows = [
        [
            g.pass_number,
            g.pass_type,
            str(g.date),
            g.vehicle_no,
            g.driver_name or '-',
            g.party_name,
            g.seed_item,
            int(g.bags_qty or 0),
            float(g.gross_weight or 0),
            float(g.tare_weight or 0),
            float(g.net_weight or 0),
            g.status,
        ]
        for g in ctx['gate_passes']
    ]
    gs = ctx['gatepass_summary']
    total_row = [
        'TOTAL', f"{gs['count']} Passes", '', '', '', '', '',
        int(gs['total_bags']),
        float(gs['total_gross_weight']),
        float(gs['total_tare_weight']),
        float(gs['total_net_weight']),
        ''
    ]
    return headers, rows, total_row


def _ledger_excel_data(ctx):
    if ctx['party']:
        headers = [
            'Date', 'Reference #', 'Entry Type', 'Party Name',
            'Crop / Particulars', 'Weight (Kg)', 'Debit (PKR)',
            'Credit (PKR)', 'Running Balance (PKR)', 'Status'
        ]
        rows = [
            [
                str(e['date']),
                e['reference'],
                e['entry_type'],
                e['party_name'],
                e['crop_name'],
                float(e['weight_kg']),
                float(e['debit']),
                float(e['credit']),
                float(e['running_balance']),
                e['status'],
            ]
            for e in ctx['ledger_entries']
        ]
        lt = ctx['ledger_totals']
        total_row = [
            'TOTAL', f"{lt['entries_count']} Entries", lt['balance_label'], ctx['party'], '',
            float(lt['total_weight']), float(lt['total_debit']),
            float(lt['total_credit']), float(lt['final_running_balance']), ''
        ]
        return headers, rows, total_row

    headers = [
        'Party Name', 'Role', 'Invoices', 'Total Weight (Kg)',
        'Total Amount (PKR)', 'Paid Amount (PKR)', 'Remaining Balance (PKR)'
    ]
    rows = [
        [
            r['party_name'],
            r['role'],
            r['invoice_count'],
            float(r['total_weight']),
            float(r['total_amount']),
            float(r['paid_amount']),
            float(r['balance_amount']),
        ]
        for r in ctx['party_ledger_summary']
    ]
    pt = ctx['party_ledger_summary_totals']
    total_row = [
        'TOTAL', f"{len(rows)} Parties", pt['invoice_count'],
        float(pt['total_weight']), float(pt['total_amount']),
        float(pt['paid_amount']), float(pt['balance_amount']),
    ]
    return headers, rows, total_row


def export_trading_report_excel(ctx, section=None):
    """Export the filtered trading report (single section or all sections) as .xlsx."""
    section = (section or ctx['report_type'] or 'all').lower()
    if section not in VALID_REPORT_TYPES:
        section = 'all'

    subtitle = _build_filter_subtitle(ctx)
    wb = openpyxl.Workbook()
    first_sheet = True

    def add_sheet(sheet_name, title, headers, rows, total_row):
        nonlocal first_sheet
        if first_sheet:
            ws = wb.active
            ws.title = sheet_name
            first_sheet = False
        else:
            ws = wb.create_sheet(title=sheet_name)
        _style_excel_sheet(ws, title, subtitle, headers, rows, total_row)

    if section in ('all', 'ledger'):
        l_title = f"Mian Traders - Party Ledger ({ctx['party']})" if ctx['party'] else "Mian Traders - Buyer & Supplier Ledger Summary"
        h, r, t = _ledger_excel_data(ctx)
        add_sheet('Party Ledger', l_title, h, r, t)

    if section in ('all', 'sales'):
        h, r, t = _sales_excel_data(ctx)
        add_sheet('Sales Report', 'Mian Traders - Trading Sales Report', h, r, t)

    if section in ('all', 'purchase'):
        h, r, t = _purchase_excel_data(ctx)
        add_sheet('Purchase Report', 'Mian Traders - Trading Purchase Report', h, r, t)

    if section in ('all', 'gatepass'):
        h, r, t = _gatepass_excel_data(ctx)
        add_sheet('Gate Pass Report', 'Mian Traders - Trading Gate Pass Report', h, r, t)

    slug = f"_{ctx['party'].replace(' ', '_')[:20]}" if ctx['party'] else ''
    filename = f"trading_{section}_report{slug}.xlsx"

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response


def export_trading_report_pdf(ctx, section=None):
    """Export the filtered trading report (single section or all sections) as a formatted PDF."""
    section = (section or ctx['report_type'] or 'all').lower()
    if section not in VALID_REPORT_TYPES:
        section = 'all'

    subtitle = _build_filter_subtitle(ctx)
    slug = f"_{ctx['party'].replace(' ', '_')[:20]}" if ctx['party'] else ''
    filename = f"trading_{section}_report{slug}.pdf"

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=18,
        leftMargin=18,
        topMargin=20,
        bottomMargin=20,
    )
    story = []
    styles = getSampleStyleSheet()

    # Company Logo if available
    try:
        company = CompanyProfile.get_instance()
        logo_path = None
        if company.logo and os.path.exists(company.logo.path):
            logo_path = company.logo.path
        elif os.path.exists('static/icon.png'):
            logo_path = 'static/icon.png'
        if logo_path:
            img = Image(logo_path, width=38, height=38)
            story.append(img)
            story.append(Spacer(1, 4))
    except Exception:
        pass

    title_style = ParagraphStyle(
        'TradingReportTitle',
        parent=styles['Heading1'],
        fontSize=15,
        textColor=colors.HexColor('#0f172a'),
        spaceAfter=4,
        alignment=1,
    )
    sub_style = ParagraphStyle(
        'TradingReportSub',
        parent=styles['Normal'],
        fontSize=8.5,
        textColor=colors.HexColor('#475569'),
        spaceAfter=10,
        alignment=1,
    )
    section_heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontSize=11,
        textColor=colors.HexColor('#0f172a'),
        spaceBefore=8,
        spaceAfter=5,
    )
    cell_style = ParagraphStyle(
        'CellText',
        parent=styles['Normal'],
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor('#0f172a'),
    )
    cell_bold_style = ParagraphStyle(
        'CellBoldText',
        parent=styles['Normal'],
        fontSize=7.8,
        leading=9.5,
        fontName='Helvetica-Bold',
        textColor=colors.HexColor('#0f172a'),
    )

    def p_cell(val, bold=False):
        return Paragraph(escape(str(val)), cell_bold_style if bold else cell_style)

    title_map = {
        'all': 'Mian Traders - Consolidated Trading Report',
        'sales': 'Mian Traders - Trading Sales Report',
        'purchase': 'Mian Traders - Trading Purchase Report',
        'gatepass': 'Mian Traders - Trading Gate Pass Report',
        'ledger': f"Mian Traders - Party Ledger ({ctx['party']})" if ctx['party'] else 'Mian Traders - Buyer & Supplier Ledger Summary',
    }
    story.append(Paragraph(escape(title_map[section]), title_style))
    story.append(Paragraph(f"Filters: {escape(subtitle)}", sub_style))

    # KPI Summary Box
    ss = ctx['sales_summary']
    ps = ctx['purchase_summary']
    gs = ctx['gatepass_summary']
    lt = ctx['ledger_totals']

    kpi_headers = [
        p_cell('Sales Total (PKR)', True),
        p_cell('Sales Balance (PKR)', True),
        p_cell('Purchase Total (PKR)', True),
        p_cell('Purchase Balance (PKR)', True),
        p_cell('Gate Passes', True),
        p_cell(lt['balance_label'], True),
    ]
    kpi_row = [
        p_cell(f"PKR {ss['total_amount']:,.2f} ({ss['count']} inv)", True),
        p_cell(f"PKR {ss['balance_amount']:,.2f}"),
        p_cell(f"PKR {ps['total_amount']:,.2f} ({ps['count']} inv)", True),
        p_cell(f"PKR {ps['balance_amount']:,.2f}"),
        p_cell(f"{gs['count']} ({gs['total_net_weight']:,.1f} Kg)"),
        p_cell(f"PKR {lt['total_balance_abs']:,.2f}", True),
    ]
    kpi_table = Table([kpi_headers, kpi_row], colWidths=[43 * mm] * 6)
    kpi_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e2e8f0')),
        ('BACKGROUND', (0, 1), (-1, 1), colors.HexColor('#f8fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(kpi_table)
    story.append(Spacer(1, 8))

    def add_pdf_table(heading, headers, data_rows, total_row, col_widths, empty_msg):
        story.append(Paragraph(escape(heading), section_heading_style))
        if not data_rows:
            story.append(Paragraph(escape(empty_msg), sub_style))
            return
        table_rows = [[p_cell(h, True) for h in headers]]
        for r in data_rows:
            table_rows.append([p_cell(v) for v in r])
        if total_row:
            table_rows.append([p_cell(v, True) for v in total_row])

        t = Table(table_rows, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#cbd5e1')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -2 if total_row else -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]
        if total_row:
            style_cmds.append(('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e2e8f0')))
        t.setStyle(TableStyle(style_cmds))
        story.append(t)
        story.append(Spacer(1, 10))

    # Override header cell style to white text for dark table headers
    dark_hdr_style = ParagraphStyle(
        'DarkHdrCell',
        parent=styles['Normal'],
        fontSize=7.5,
        leading=9.5,
        fontName='Helvetica-Bold',
        textColor=colors.white,
    )

    def add_pdf_table_dark_hdr(heading, headers, data_rows, total_row, col_widths, empty_msg):
        story.append(Paragraph(escape(heading), section_heading_style))
        if not data_rows:
            story.append(Paragraph(escape(empty_msg), cell_style))
            story.append(Spacer(1, 6))
            return
        table_rows = [[Paragraph(escape(str(h)), dark_hdr_style) for h in headers]]
        for r in data_rows:
            table_rows.append([p_cell(v) for v in r])
        if total_row:
            table_rows.append([p_cell(v, True) for v in total_row])

        t = Table(table_rows, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#cbd5e1')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -2 if total_row else -1), [colors.white, colors.HexColor('#f8fafc')]),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]
        if total_row:
            style_cmds.append(('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e2e8f0')))
        t.setStyle(TableStyle(style_cmds))
        story.append(t)
        story.append(Spacer(1, 10))

    # Ledger section
    if section in ('all', 'ledger'):
        if ctx['party']:
            l_headers = ['Date', 'Ref #', 'Entry Type', 'Crop', 'Wt (Kg)', 'Debit (PKR)', 'Credit (PKR)', 'Running Bal (PKR)', 'Status']
            l_rows = [
                [
                    str(e['date']),
                    e['reference'],
                    e['entry_type'],
                    e['crop_name'],
                    f"{e['weight_kg']:,.1f}",
                    f"{e['debit']:,.0f}" if e['debit'] else '-',
                    f"{e['credit']:,.0f}" if e['credit'] else '-',
                    f"{e['running_balance']:,.0f}",
                    e['status'],
                ]
                for e in ctx['ledger_entries']
            ]
            l_total = [
                'TOTAL',
                f"{lt['entries_count']} Entries",
                lt['balance_label'],
                '',
                f"{lt['total_weight']:,.1f}",
                f"{lt['total_debit']:,.0f}",
                f"{lt['total_credit']:,.0f}",
                f"PKR {lt['total_balance_abs']:,.0f}",
                '',
            ]
            add_pdf_table_dark_hdr(
                f"Party Ledger Statement: {ctx['party']} (Total Amount: PKR {lt['total_amount']:,.2f})",
                l_headers, l_rows, l_total,
                [22 * mm, 24 * mm, 36 * mm, 32 * mm, 20 * mm, 28 * mm, 28 * mm, 38 * mm, 20 * mm],
                "No ledger transactions found for the selected party and filters."
            )
        else:
            p_headers = ['Party Name', 'Role', 'Invoices', 'Total Weight (Kg)', 'Total Amount (PKR)', 'Paid Amount (PKR)', 'Balance (PKR)']
            p_rows = [
                [
                    r['party_name'],
                    r['role'],
                    str(r['invoice_count']),
                    f"{r['total_weight']:,.1f}",
                    f"PKR {r['total_amount']:,.0f}",
                    f"PKR {r['paid_amount']:,.0f}",
                    f"PKR {r['balance_amount']:,.0f}",
                ]
                for r in ctx['party_ledger_summary']
            ]
            pt = ctx['party_ledger_summary_totals']
            p_total = [
                'TOTAL',
                f"{len(p_rows)} Parties",
                str(pt['invoice_count']),
                f"{pt['total_weight']:,.1f}",
                f"PKR {pt['total_amount']:,.0f}",
                f"PKR {pt['paid_amount']:,.0f}",
                f"PKR {pt['balance_amount']:,.0f}",
            ]
            add_pdf_table_dark_hdr(
                "Buyer & Supplier Ledger Summary",
                p_headers, p_rows, p_total,
                [60 * mm, 26 * mm, 22 * mm, 34 * mm, 40 * mm, 40 * mm, 38 * mm],
                "No buyer or supplier transactions found matching filters."
            )

    # Sales section
    if section in ('all', 'sales'):
        s_headers = ['Invoice #', 'Date', 'Buyer / Customer', 'Crop', 'Wt (Kg)', 'Rate/40Kg', 'Total (PKR)', 'Paid (PKR)', 'Balance (PKR)', 'Status']
        s_rows = [
            [
                s.invoice_number,
                str(s.date),
                s.customer_name,
                s.crop_name or 'Crop',
                f"{s.crop_weight:,.1f}",
                f"{s.rate_per_40kg:,.0f}",
                f"{s.total_amount:,.0f}",
                f"{s.paid_amount:,.0f}",
                f"{s.balance_amount:,.0f}",
                s.payment_status,
            ]
            for s in ctx['sales_invoices']
        ]
        s_total = [
            'TOTAL', f"{ss['count']} Inv", '', '',
            f"{ss['total_weight']:,.1f}", '',
            f"PKR {ss['total_amount']:,.0f}",
            f"PKR {ss['paid_amount']:,.0f}",
            f"PKR {ss['balance_amount']:,.0f}",
            '',
        ]
        add_pdf_table_dark_hdr(
            "Trading Sales Report",
            s_headers, s_rows, s_total,
            [22 * mm, 22 * mm, 42 * mm, 32 * mm, 22 * mm, 22 * mm, 28 * mm, 26 * mm, 26 * mm, 18 * mm],
            "No trading sales invoices found matching filters."
        )

    # Purchase section
    if section in ('all', 'purchase'):
        pr_headers = ['Invoice #', 'Date', 'Supplier / Grower', 'Crop', 'Wt (Kg)', 'Rate/40Kg', 'Total (PKR)', 'Paid (PKR)', 'Balance (PKR)', 'Status']
        pr_rows = [
            [
                p.invoice_number,
                str(p.date),
                p.supplier_name,
                p.crop_name or 'Crop',
                f"{p.crop_weight:,.1f}",
                f"{p.rate_per_40kg:,.0f}",
                f"{p.total_amount:,.0f}",
                f"{p.paid_amount:,.0f}",
                f"{p.balance_amount:,.0f}",
                p.payment_status,
            ]
            for p in ctx['purchase_invoices']
        ]
        pr_total = [
            'TOTAL', f"{ps['count']} Inv", '', '',
            f"{ps['total_weight']:,.1f}", '',
            f"PKR {ps['total_amount']:,.0f}",
            f"PKR {ps['paid_amount']:,.0f}",
            f"PKR {ps['balance_amount']:,.0f}",
            '',
        ]
        add_pdf_table_dark_hdr(
            "Trading Purchase Report",
            pr_headers, pr_rows, pr_total,
            [22 * mm, 22 * mm, 42 * mm, 32 * mm, 22 * mm, 22 * mm, 28 * mm, 26 * mm, 26 * mm, 18 * mm],
            "No trading purchase invoices found matching filters."
        )

    # Gate Pass section
    if section in ('all', 'gatepass'):
        g_headers = ['Pass #', 'Type', 'Date', 'Vehicle #', 'Party Name', 'Seed Variety / Lot', 'Bags', 'Gross (Kg)', 'Tare (Kg)', 'Net (Kg)', 'Status']
        g_rows = [
            [
                g.pass_number,
                g.pass_type,
                str(g.date),
                g.vehicle_no,
                g.party_name,
                g.seed_item,
                str(g.bags_qty),
                f"{g.gross_weight:,.1f}",
                f"{g.tare_weight:,.1f}",
                f"{g.net_weight:,.1f}",
                g.status,
            ]
            for g in ctx['gate_passes']
        ]
        g_total = [
            'TOTAL', f"{gs['count']} Pass", '', '', '', '',
            str(gs['total_bags']),
            f"{gs['total_gross_weight']:,.1f}",
            f"{gs['total_tare_weight']:,.1f}",
            f"{gs['total_net_weight']:,.1f}",
            '',
        ]
        add_pdf_table_dark_hdr(
            "Trading Gate Pass Report",
            g_headers, g_rows, g_total,
            [20 * mm, 18 * mm, 22 * mm, 24 * mm, 38 * mm, 40 * mm, 16 * mm, 21 * mm, 21 * mm, 22 * mm, 18 * mm],
            "No trading gate passes found matching filters."
        )

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    response.write(pdf)
    return response
