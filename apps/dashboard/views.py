import json
from datetime import timedelta
from decimal import Decimal
from django.core.exceptions import PermissionDenied
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.views import View
from django.utils import timezone
from django.db.models import Sum, Count, Q, Avg
from django.http import JsonResponse

from .models import WebsiteInquiry, WebsiteFeedback

from apps.sales.models import SalesInvoice, SalesItem
from apps.purchases.models import PurchaseInvoice
from apps.customers.models import Customer
from apps.suppliers.models import Supplier
from apps.seeds.models import Seed, SeedBatch, CropType
from apps.gatepass.models import GatePass
from apps.expenses.models import Expense
from apps.wastage.models import WastageStock, WastageInvoice
from apps.settings_app.models import CompanyProfile


def get_dashboard_metrics():
    """Calculate real-time executive dashboard metrics including Daily, Monthly, Quarterly, and Yearly breakdowns."""
    today = timezone.now().date()
    current_year = today.year
    current_month = today.month

    # ── 1. Daily (Today) ──
    today_sales = float(SalesInvoice.objects.filter(date=today).aggregate(t=Sum('grand_total'))['t'] or 0)
    today_purchases = float(PurchaseInvoice.objects.filter(date=today).aggregate(t=Sum('grand_total'))['t'] or 0)

    # ── 2. Monthly (This Month) ──
    month_sales = float(SalesInvoice.objects.filter(
        date__year=current_year, date__month=current_month
    ).aggregate(t=Sum('grand_total'))['t'] or 0)

    month_purchases = float(PurchaseInvoice.objects.filter(
        date__year=current_year, date__month=current_month
    ).aggregate(t=Sum('grand_total'))['t'] or 0)

    # ── 3. Quarterly (This Quarter) ──
    current_quarter = (current_month - 1) // 3 + 1
    q_start_month = (current_quarter - 1) * 3 + 1
    q_end_month = current_quarter * 3

    quarter_sales = float(SalesInvoice.objects.filter(
        date__year=current_year, date__month__gte=q_start_month, date__month__lte=q_end_month
    ).aggregate(t=Sum('grand_total'))['t'] or 0)

    quarter_purchases = float(PurchaseInvoice.objects.filter(
        date__year=current_year, date__month__gte=q_start_month, date__month__lte=q_end_month
    ).aggregate(t=Sum('grand_total'))['t'] or 0)

    # ── 4. Yearly (This Year) ──
    year_sales = float(SalesInvoice.objects.filter(date__year=current_year).aggregate(t=Sum('grand_total'))['t'] or 0)
    year_purchases = float(PurchaseInvoice.objects.filter(date__year=current_year).aggregate(t=Sum('grand_total'))['t'] or 0)

    # ── Customer / Supplier Counts ──
    total_customers = Customer.objects.filter(is_active=True).count()
    total_suppliers = Supplier.objects.filter(is_active=True).count()

    # ── Seed Clean Stock (Dual UOM: KG & Bags) ──
    all_seeds = list(Seed.objects.prefetch_related('batches').all())
    clean_stock_kg = float(sum((s.get_total_stock_kg() for s in all_seeds), Decimal('0.00')))
    total_clean_bags = sum((s.get_total_available_bags() for s in all_seeds), 0)
    total_seed_stock = clean_stock_kg
    low_stock_count = sum(1 for s in all_seeds if s.get_total_available_bags() <= s.min_stock_alert)

    all_batches = list(SeedBatch.objects.all())
    expired_stock_count = sum(1 for b in all_batches if b.is_expired() and b.current_qty > 0)

    # ── Wastage Stock & Revenue Metrics ──
    try:
        total_wastage_stock_kg = float(WastageStock.objects.aggregate(t=Sum('current_stock_kg'))['t'] or 0)
        month_wastage_revenue = float(WastageInvoice.objects.filter(
            date__year=current_year, date__month=current_month
        ).aggregate(t=Sum('grand_total'))['t'] or 0)
        year_wastage_revenue = float(WastageInvoice.objects.filter(
            date__year=current_year
        ).aggregate(t=Sum('grand_total'))['t'] or 0)
        total_wastage_revenue = float(WastageInvoice.objects.aggregate(t=Sum('grand_total'))['t'] or 0)
    except Exception:
        total_wastage_stock_kg = 0.0
        month_wastage_revenue = 0.0
        year_wastage_revenue = 0.0
        total_wastage_revenue = 0.0

    # ── Financial Totals ──
    total_sales_revenue = float(SalesInvoice.objects.aggregate(t=Sum('grand_total'))['t'] or 0)
    total_purchase_cost = float(PurchaseInvoice.objects.aggregate(t=Sum('grand_total'))['t'] or 0)
    total_expenses = float(Expense.objects.aggregate(t=Sum('amount'))['t'] or 0)

    # ── Combined Operations & Consolidated Financials ──
    aggregate_handled_weight = clean_stock_kg + total_wastage_stock_kg
    consolidated_gross_sales = total_sales_revenue + total_wastage_revenue
    consolidated_gross_profit = consolidated_gross_sales - total_purchase_cost - total_expenses
    consolidated_month_sales = month_sales + month_wastage_revenue

    # ── Receivables & Payables ──
    pending_receivables = float(SalesInvoice.objects.filter(
        payment_status__in=['Unpaid', 'Partial']
    ).aggregate(t=Sum('grand_total') - Sum('paid_amount'))['t'] or 0)

    pending_payables = float(PurchaseInvoice.objects.filter(
        payment_status__in=['Unpaid', 'Partial']
    ).aggregate(t=Sum('grand_total') - Sum('paid_amount'))['t'] or 0)

    unpaid_sales_count = SalesInvoice.objects.filter(payment_status__in=['Unpaid', 'Partial']).count()
    unpaid_purchase_count = PurchaseInvoice.objects.filter(payment_status__in=['Unpaid', 'Partial']).count()

    gross_profit = total_sales_revenue - total_purchase_cost - total_expenses

    # ── Monthly Breakdown (Jan-Dec Current Year) ──
    month_labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    monthly_sales_arr = []
    monthly_purchases_arr = []
    for m in range(1, 13):
        ms = float(SalesInvoice.objects.filter(date__year=current_year, date__month=m).aggregate(t=Sum('grand_total'))['t'] or 0)
        mp = float(PurchaseInvoice.objects.filter(date__year=current_year, date__month=m).aggregate(t=Sum('grand_total'))['t'] or 0)
        monthly_sales_arr.append(ms)
        monthly_purchases_arr.append(mp)

    # ── Quarterly Breakdown (Q1..Q4 Current Year) ──
    quarter_labels = ['Q1 (Jan-Mar)', 'Q2 (Apr-Jun)', 'Q3 (Jul-Sep)', 'Q4 (Oct-Dec)']
    quarterly_sales_arr = []
    quarterly_purchases_arr = []
    for q in range(1, 5):
        qs_m_start = (q - 1) * 3 + 1
        qs_m_end = q * 3
        qs = float(SalesInvoice.objects.filter(date__year=current_year, date__month__gte=qs_m_start, date__month__lte=qs_m_end).aggregate(t=Sum('grand_total'))['t'] or 0)
        qp = float(PurchaseInvoice.objects.filter(date__year=current_year, date__month__gte=qs_m_start, date__month__lte=qs_m_end).aggregate(t=Sum('grand_total'))['t'] or 0)
        quarterly_sales_arr.append(qs)
        quarterly_purchases_arr.append(qp)

    # ── Daily Breakdown (Last 14 Days) ──
    daily_labels = []
    daily_sales_arr = []
    daily_purchases_arr = []
    for i in range(13, -1, -1):
        day_d = today - timedelta(days=i)
        daily_labels.append(day_d.strftime('%b %d'))
        ds = float(SalesInvoice.objects.filter(date=day_d).aggregate(t=Sum('grand_total'))['t'] or 0)
        dp = float(PurchaseInvoice.objects.filter(date=day_d).aggregate(t=Sum('grand_total'))['t'] or 0)
        daily_sales_arr.append(ds)
        daily_purchases_arr.append(dp)

    # ── Yearly Breakdown (Last 5 Years) ──
    yearly_labels = [str(current_year - i) for i in range(4, -1, -1)]
    yearly_sales_arr = []
    yearly_purchases_arr = []
    for yr_str in yearly_labels:
        yr = int(yr_str)
        ys = float(SalesInvoice.objects.filter(date__year=yr).aggregate(t=Sum('grand_total'))['t'] or 0)
        yp = float(PurchaseInvoice.objects.filter(date__year=yr).aggregate(t=Sum('grand_total'))['t'] or 0)
        yearly_sales_arr.append(ys)
        yearly_purchases_arr.append(yp)

    # ── Recent Transactions ──
    recent_invoices = list(SalesInvoice.objects.select_related('customer').order_by('-id')[:6].values(
        'id', 'invoice_number', 'customer__name', 'grand_total', 'payment_status', 'date'
    ))
    for inv in recent_invoices:
        inv['date'] = str(inv['date'])
        inv['grand_total'] = float(inv['grand_total'])

    recent_purchases = list(PurchaseInvoice.objects.select_related('supplier').order_by('-id')[:5].values(
        'id', 'invoice_number', 'supplier__name', 'grand_total', 'payment_status', 'date'
    ))
    for pur in recent_purchases:
        pur['date'] = str(pur['date'])
        pur['grand_total'] = float(pur['grand_total'])

    top_seeds = list(SalesItem.objects.values('seed__name').annotate(
        total_qty=Sum('quantity')
    ).order_by('-total_qty')[:6])

    return {
        # Periodic KPI Totals
        'today_sales': today_sales,
        'today_purchases': today_purchases,
        'month_sales': month_sales,
        'month_purchases': month_purchases,
        'quarter_sales': quarter_sales,
        'quarter_purchases': quarter_purchases,
        'year_sales': year_sales,
        'year_purchases': year_purchases,
        'current_quarter': current_quarter,
        'current_month': current_month,
        'current_year': current_year,

        # General Counts & Financials
        'total_customers': total_customers,
        'total_suppliers': total_suppliers,
        'total_seed_stock': total_seed_stock,
        'clean_stock_kg': clean_stock_kg,
        'total_clean_bags': total_clean_bags,
        'total_wastage_stock_kg': total_wastage_stock_kg,
        'month_wastage_revenue': month_wastage_revenue,
        'year_wastage_revenue': year_wastage_revenue,
        'total_wastage_revenue': total_wastage_revenue,
        'aggregate_handled_weight': aggregate_handled_weight,
        'consolidated_gross_sales': consolidated_gross_sales,
        'consolidated_gross_profit': consolidated_gross_profit,
        'consolidated_month_sales': consolidated_month_sales,
        'low_stock_count': low_stock_count,
        'expired_stock_count': expired_stock_count,
        'total_sales_revenue': total_sales_revenue,
        'total_purchase_cost': total_purchase_cost,
        'total_expenses': total_expenses,
        'gross_profit': gross_profit,

        # AR / AP
        'pending_receivables': pending_receivables,
        'pending_payables': pending_payables,
        'unpaid_sales_count': unpaid_sales_count,
        'unpaid_purchase_count': unpaid_purchase_count,

        # Chart Series
        'month_labels': month_labels,
        'monthly_sales': monthly_sales_arr,
        'monthly_purchases': monthly_purchases_arr,
        'quarter_labels': quarter_labels,
        'quarterly_sales': quarterly_sales_arr,
        'quarterly_purchases': quarterly_purchases_arr,
        'daily_labels': daily_labels,
        'daily_sales': daily_sales_arr,
        'daily_purchases': daily_purchases_arr,
        'yearly_labels': yearly_labels,
        'yearly_sales': yearly_sales_arr,
        'yearly_purchases': yearly_purchases_arr,

        # Lists
        'recent_invoices': recent_invoices,
        'recent_purchases': recent_purchases,
        'top_seeds': top_seeds,
    }


class DashboardHomeView(LoginRequiredMixin, View):
    template_name = 'dashboard/index.html'

    def get(self, request):
        metrics = get_dashboard_metrics()
        recent_gatepasses = GatePass.objects.order_by('-id')[:5]

        context = {
            **metrics,
            'recent_gatepasses': recent_gatepasses,
            'month_labels_json': json.dumps(metrics['month_labels']),
            'monthly_sales_json': json.dumps(metrics['monthly_sales']),
            'monthly_purchases_json': json.dumps(metrics['monthly_purchases']),
            'quarter_labels_json': json.dumps(metrics['quarter_labels']),
            'quarterly_sales_json': json.dumps(metrics['quarterly_sales']),
            'quarterly_purchases_json': json.dumps(metrics['quarterly_purchases']),
            'daily_labels_json': json.dumps(metrics['daily_labels']),
            'daily_sales_json': json.dumps(metrics['daily_sales']),
            'daily_purchases_json': json.dumps(metrics['daily_purchases']),
            'yearly_labels_json': json.dumps(metrics['yearly_labels']),
            'yearly_sales_json': json.dumps(metrics['yearly_sales']),
            'yearly_purchases_json': json.dumps(metrics['yearly_purchases']),
        }
        return render(request, self.template_name, context)


class DashboardApiView(LoginRequiredMixin, View):
    """Real-time JSON API endpoint for auto-updating dashboard data without full page refresh."""
    def get(self, request):
        metrics = get_dashboard_metrics()
        return JsonResponse({'success': True, 'metrics': metrics})


class PublicWebsiteView(View):
    """Public Front-End Website for Nowshera Seeds Corporation.
    Showcases seeds of all types, quality processing, company heritage,
    clear contact information, and top-right portal sign-in."""
    template_name = 'website/index.html'

    def get(self, request):
        company = CompanyProfile.get_instance()
        active_db_seeds = []
        crop_types = CropType.objects.all()

        # Official seeds catalog for public website
        catalog = [
            {
                'category': 'Cotton Seeds',
                'category_ur': 'کپاس کے تصدیق شدہ بیج (بی ٹی، نان بی ٹی، ٹرپل جین)',
                'slug': 'cotton',
                'icon': 'fa-cloud',
                'color': '#2563eb',
                'description': 'Certified Bt, Non-Bt, and cutting-edge Triple Gene cotton seed varieties engineered for high boll retention, CLCuV tolerance, and superior spinning micronaire.',
                'varieties': [
                    # --- Bt Varieties ---
                    {
                        'name': 'SS-32 BT',
                        'variety_code': 'COT-BT-SS32',
                        'sub_type': 'Bt Variety',
                        'sub_type_slug': 'bt',
                        'yield_potential': '45 - 55 Maunds / Acre',
                        'maturity': '135 - 145 Days',
                        'resistance': 'Spotted & American Bollworm Defense',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Heavy sympodial branching, large boll size (4.0g), high ginning outturn (GOT 41.5%)',
                        'badge': 'Bt Certified',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'BT-191',
                        'variety_code': 'COT-BT-191',
                        'sub_type': 'Bt Variety',
                        'sub_type_slug': 'bt',
                        'yield_potential': '42 - 50 Maunds / Acre',
                        'maturity': '130 - 140 Days',
                        'resistance': 'Bollworm & Weather Stress Resistant',
                        'packing': '10 Kg Bag',
                        'features': 'Early picking variety, drought hardy, good staple length (28.5mm), heat tolerant',
                        'badge': 'Bt Certified',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'N-878 (NIAB 878)',
                        'variety_code': 'COT-BT-N878',
                        'sub_type': 'Bt Variety',
                        'sub_type_slug': 'bt',
                        'yield_potential': '44 - 52 Maunds / Acre',
                        'maturity': '135 - 142 Days',
                        'resistance': 'CLCuV & Sucking Pest Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Erect plant architecture, dense fruiting nodes, high seed index with heavy bolls',
                        'badge': 'High Yield Bt',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'BT-737',
                        'variety_code': 'COT-BT-737',
                        'sub_type': 'Bt Variety',
                        'sub_type_slug': 'bt',
                        'yield_potential': '40 - 48 Maunds / Acre',
                        'maturity': '130 - 138 Days',
                        'resistance': 'Armyworm & Heliothis Resistant',
                        'packing': '10 Kg Bag',
                        'features': 'Compact growth habit, uniform boll opening, fast and clean hand picking',
                        'badge': 'Bt Certified',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'CRIS-682',
                        'variety_code': 'COT-BT-C682',
                        'sub_type': 'Bt Variety',
                        'sub_type_slug': 'bt',
                        'yield_potential': '42 - 52 Maunds / Acre',
                        'maturity': '135 - 145 Days',
                        'resistance': 'High Temperature & CLCuV Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Adapted for Southern Punjab and Sindh canal commands, excellent ginning turnout',
                        'badge': 'Climate Resilient',
                        'season': 'Kharif (Summer)'
                    },
                    # --- Non-BT Varieties ---
                    {
                        'name': 'NIAB Kiran',
                        'variety_code': 'COT-NBT-KIRAN',
                        'sub_type': 'Non-BT Variety',
                        'sub_type_slug': 'non-bt',
                        'yield_potential': '38 - 46 Maunds / Acre',
                        'maturity': '140 - 150 Days',
                        'resistance': 'Sucking Pests (Jassid/Thrips) Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Supreme fiber strength, fine micronaire (4.0-4.3), premium textile mill grading',
                        'badge': 'Non-BT Premium',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'NIAB-2008',
                        'variety_code': 'COT-NBT-2008',
                        'sub_type': 'Non-BT Variety',
                        'sub_type_slug': 'non-bt',
                        'yield_potential': '36 - 44 Maunds / Acre',
                        'maturity': '140 - 148 Days',
                        'resistance': 'Broad Field Adaptation & Heat Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Time-tested non-Bt benchmark, extensive root system, high seedling emergence',
                        'badge': 'Non-BT Standard',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Z-33',
                        'variety_code': 'COT-NBT-Z33',
                        'sub_type': 'Non-BT Variety',
                        'sub_type_slug': 'non-bt',
                        'yield_potential': '38 - 45 Maunds / Acre',
                        'maturity': '135 - 142 Days',
                        'resistance': 'Leaf Burn & Moderate Pest Tolerant',
                        'packing': '10 Kg Bag',
                        'features': 'Prolific middle sympodial bolls, synchronous bursting, uniform staple length',
                        'badge': 'Non-BT Certified',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'JS-212',
                        'variety_code': 'COT-NBT-JS212',
                        'sub_type': 'Non-BT Variety',
                        'sub_type_slug': 'non-bt',
                        'yield_potential': '35 - 43 Maunds / Acre',
                        'maturity': '130 - 138 Days',
                        'resistance': 'Whitefly & Aphid Resilient',
                        'packing': '10 Kg Bag',
                        'features': 'Early maturity suited for wheat-cotton relay cropping, easy picking',
                        'badge': 'Non-BT Certified',
                        'season': 'Kharif (Summer)'
                    },
                    # --- Triple Gene Varieties ---
                    {
                        'name': 'BS-513 Triple Gene',
                        'variety_code': 'COT-TG-BS513',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '50 - 62 Maunds / Acre',
                        'maturity': '135 - 145 Days',
                        'resistance': 'Cry1Ac + Cry2Ab + Roundup Ready Glyphosate Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'High boll weight (4.3g), total immunity to Pink Bollworm, weed management with glyphosate',
                        'badge': 'Triple Gene ⭐',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'MR-2 Triple Gene',
                        'variety_code': 'COT-TG-MR2',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '46 - 56 Maunds / Acre',
                        'maturity': '132 - 140 Days',
                        'resistance': 'Lepidopteran Pests & Glyphosate Tolerant',
                        'packing': '10 Kg Bag',
                        'features': 'Stout main stem, heavy lower/middle bolls, stays green till final harvest',
                        'badge': 'Triple Gene ⭐',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'FH-1148 Triple Gene',
                        'variety_code': 'COT-TG-FH1148',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '50 - 60 Maunds / Acre',
                        'maturity': '135 - 145 Days',
                        'resistance': 'Dual Cry Toxin + Herbicide Tolerance',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Vigorous tillering and canopy, exceptional GOT (42%), top performer in South Punjab',
                        'badge': 'High Yield TG',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Asad-2 Triple Gene',
                        'variety_code': 'COT-TG-ASD2',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '45 - 55 Maunds / Acre',
                        'maturity': '130 - 140 Days',
                        'resistance': 'Bollworm Complex & Weedicide Immune',
                        'packing': '10 Kg Bag',
                        'features': 'Compact frame, high fruit-bearing density, fast initial flush of fruiting points',
                        'badge': 'Triple Gene',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Cyto-409 Triple Gene',
                        'variety_code': 'COT-TG-CY409',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '48 - 58 Maunds / Acre',
                        'maturity': '135 - 142 Days',
                        'resistance': 'CLCuV Virus & Insect Defense',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Unmatched boll retention in peak 45°C+ summer heat, high lint quality',
                        'badge': 'Heat Tolerant TG',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Cyto-433 Triple Gene',
                        'variety_code': 'COT-TG-CY433',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '47 - 57 Maunds / Acre',
                        'maturity': '132 - 140 Days',
                        'resistance': 'Complete Bollworm & Herbicide Protection',
                        'packing': '10 Kg Bag',
                        'features': 'Superior micronaire and fiber length, deep root architecture for moisture efficiency',
                        'badge': 'Triple Gene',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'BS-315 Triple Gene',
                        'variety_code': 'COT-TG-BS315',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '46 - 55 Maunds / Acre',
                        'maturity': '130 - 138 Days',
                        'resistance': 'Pink Bollworm Defense & Glyphosate Ready',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Rapid fruit load, uniform boll size, high lint recovery percentage',
                        'badge': 'Triple Gene',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Nowshera-9922 Triple Gene',
                        'variety_code': 'COT-TG-NOW9922',
                        'sub_type': 'Triple Gene Variety',
                        'sub_type_slug': 'triple-gene',
                        'yield_potential': '52 - 65 Maunds / Acre',
                        'maturity': '130 - 142 Days',
                        'resistance': 'Elite Triple Gene Protection (Pink Bollworm Immune + Glyphosate Tolerant)',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Nowshera Seeds proprietary flagship variety; huge 4.5g bolls, extreme heat resistance, peak GOT (42.5%)',
                        'badge': 'Nowshera Flagship ⭐',
                        'season': 'Kharif (Summer)'
                    },
                ]
            },
            {
                'category': 'Wheat Seeds',
                'category_ur': 'گندم کے تصدیق شدہ بیج',
                'slug': 'wheat',
                'icon': 'fa-wheat-awn',
                'color': '#059669',
                'description': 'High-tillering, rust-immune certified wheat varieties engineered for bumper grain weight and climate resilience across Punjab and Sindh.',
                'varieties': [
                    {
                        'name': 'Akbar-19 Certified',
                        'variety_code': 'WHT-AKB-19',
                        'yield_potential': '65 - 72 Maunds / Acre',
                        'maturity': '125 - 130 Days',
                        'resistance': 'Yellow & Brown Rust Immune',
                        'packing': '50 Kg Bag',
                        'features': 'Bold amber grains, superior chapati quality, strong lodging resistance',
                        'badge': 'Top Seller ⭐',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Dilkash-20 Certified',
                        'variety_code': 'WHT-DLK-20',
                        'yield_potential': '64 - 70 Maunds / Acre',
                        'maturity': '128 - 132 Days',
                        'resistance': 'Heat Stress & Stripe Rust Tolerant',
                        'packing': '50 Kg Bag',
                        'features': 'Thrives in normal and late sowing schedules, high protein index',
                        'badge': 'High Yield ⭐',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Ghazi Certified',
                        'variety_code': 'WHT-GHZ-19',
                        'yield_potential': '60 - 66 Maunds / Acre',
                        'maturity': '122 - 126 Days',
                        'resistance': 'Broad Spectrum Rust & Smut Resistance',
                        'packing': '50 Kg Bag',
                        'features': 'Early maturity ideal for cotton-wheat and sugarcane rotations, solid tillers',
                        'badge': 'Early Harvest',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Fakhr-e-Bhakkar Certified',
                        'variety_code': 'WHT-FKB-20',
                        'yield_potential': '60 - 68 Maunds / Acre',
                        'maturity': '124 - 128 Days',
                        'resistance': 'Drought & Heat Stress Tolerant',
                        'packing': '50 Kg Bag',
                        'features': 'Engineered for sandy loam, Thal, and lower water consumption zones',
                        'badge': 'Drought Hardy',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Nawab-21 Certified',
                        'variety_code': 'WHT-NWB-21',
                        'yield_potential': '62 - 70 Maunds / Acre',
                        'maturity': '126 - 130 Days',
                        'resistance': 'Modern Rust Strains & Spot Blotch Resistant',
                        'packing': '50 Kg Bag',
                        'features': 'Sturdy medium-tall stem, dense head filling, high test weight and flour yield',
                        'badge': 'New Release',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Arooj-22 Certified',
                        'variety_code': 'WHT-ARJ-22',
                        'yield_potential': '65 - 74 Maunds / Acre',
                        'maturity': '124 - 128 Days',
                        'resistance': 'Leaf, Stem & Stripe Rust Immune',
                        'packing': '50 Kg Bag',
                        'features': 'Latest high-potential release with thick awned spikes and exceptional tillering',
                        'badge': 'Bumper Crop ⭐',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Sawera Certified',
                        'variety_code': 'WHT-SWR-01',
                        'yield_potential': '58 - 65 Maunds / Acre',
                        'maturity': '120 - 125 Days',
                        'resistance': 'Powdery Mildew & Rust Tolerant',
                        'packing': '50 Kg Bag',
                        'features': 'Early vigorous growth, amber semi-hard grains, ideal for late winter planting',
                        'badge': 'Certified Seed',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Falak Certified',
                        'variety_code': 'WHT-FLK-01',
                        'yield_potential': '60 - 67 Maunds / Acre',
                        'maturity': '125 - 130 Days',
                        'resistance': 'Terminal Heat Stress & Rust Resistant',
                        'packing': '50 Kg Bag',
                        'features': 'Uniform golden canopy, heavy grain plumpness, premium market price in mandis',
                        'badge': 'High Quality',
                        'season': 'Rabi (Winter)'
                    },
                ]
            },
            {
                'category': 'Paddy / Rice Seeds',
                'category_ur': 'دھان / چاول کے تصدیق شدہ بیج',
                'slug': 'paddy',
                'icon': 'fa-bowl-rice',
                'color': '#0d9488',
                'description': 'Aromatic extra-long grain Basmati, heavy-yielding coarse paddy, and elite hybrid rice seeds with high head-rice milling recovery.',
                'varieties': [
                    {
                        'name': 'Kainat 1121 Extra Long Basmati',
                        'variety_code': 'RCE-1121-KN',
                        'yield_potential': '52 - 62 Maunds / Acre',
                        'maturity': '120 - 125 Days',
                        'resistance': 'Bacterial Leaf Blight & Lodging Resistant',
                        'packing': '20 Kg Bag & 40 Kg Bag',
                        'features': 'World-renowned 8.4mm raw grain length, pristine aroma, 2.5x cooked elongation',
                        'badge': 'Export Quality ⭐',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Super 515 Certified Basmati',
                        'variety_code': 'RCE-SUP-515',
                        'yield_potential': '50 - 58 Maunds / Acre',
                        'maturity': '112 - 118 Days',
                        'resistance': 'Blast & Brown Plant Hopper Tolerant',
                        'packing': '20 Kg Bag & 40 Kg Bag',
                        'features': 'Shorter growth duration, rich traditional aroma, excellent milling recovery',
                        'badge': 'High Aroma',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Basmati 1509 Certified',
                        'variety_code': 'RCE-BSM-1509',
                        'yield_potential': '55 - 65 Maunds / Acre',
                        'maturity': '105 - 112 Days',
                        'resistance': 'Stem Borer & Lodging Tolerant',
                        'packing': '20 Kg Bag & 40 Kg Bag',
                        'features': 'Ultra short-duration basmati saving 2-3 irrigations; slender grain, fast rotation',
                        'badge': 'Fast Harvest ⭐',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'IR-9 Coarse Paddy',
                        'variety_code': 'RCE-IR-9',
                        'yield_potential': '75 - 90 Maunds / Acre',
                        'maturity': '115 - 122 Days',
                        'resistance': 'Salinity & Waterlogging Resilient',
                        'packing': '40 Kg & 50 Kg Bag',
                        'features': 'Heavy yielding coarse paddy, high head-rice recovery percentage, disease hardy',
                        'badge': 'Maximum Yield',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'IR-6 Proven Coarse Paddy',
                        'variety_code': 'RCE-IR-6',
                        'yield_potential': '70 - 85 Maunds / Acre',
                        'maturity': '118 - 125 Days',
                        'resistance': 'Hard-Paddy Disease & Insect Resilient',
                        'packing': '40 Kg & 50 Kg Bag',
                        'features': 'Proven benchmark for Sindh & Punjab canal commands, excellent milling and parboiling traits',
                        'badge': 'Proven Performer',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Hybrid 9922 High-Yield Paddy',
                        'variety_code': 'RCE-HYB-9922',
                        'yield_potential': '90 - 110 Maunds / Acre',
                        'maturity': '110 - 115 Days',
                        'resistance': 'Panicle Blast & Bacterial Blight Immune',
                        'packing': '10 Kg & 20 Kg Bag',
                        'features': 'Elite hybrid vigor, massive 250+ grain panicles, record-breaking harvest yields',
                        'badge': 'Record Yield ⭐',
                        'season': 'Kharif (Summer)'
                    },
                ]
            },
            {
                'category': 'Corn & Maize Hybrids',
                'category_ur': 'مکئی کے ہائبرڈ بیج',
                'slug': 'corn',
                'icon': 'fa-cubes-stacked',
                'color': '#d97706',
                'description': 'Superior hybrid corn for dual-purpose grain and green silage, producing uniform deep cobs and exceptional starch content.',
                'varieties': [
                    {
                        'name': 'Double Cross Hybrid Corn',
                        'variety_code': 'COR-DBL-CRS',
                        'yield_potential': '100 - 120 Maunds / Acre',
                        'maturity': '100 - 108 Days',
                        'resistance': 'Heat Stress & Common Smut Tolerant',
                        'packing': '10 Kg & 20 Kg Bag',
                        'features': 'Double-cross hybrid genetics delivering broad adaptability, uniform cob setting, high test weight',
                        'badge': 'Broad Adaptability',
                        'season': 'Spring & Autumn'
                    },
                    {
                        'name': 'Nowshera-9922 Prime Hybrid Corn',
                        'variety_code': 'COR-NOW-9922',
                        'yield_potential': '120 - 140 Maunds Grain / 600+ Maunds Silage',
                        'maturity': '105 - 110 Days',
                        'resistance': 'Stalk Rot & Leaf Blight Immune',
                        'packing': '10 Kg & 20 Kg Bag',
                        'features': 'Flagship dual-purpose hybrid: deep flint orange kernels, 16 kernel rows per cob, high digestible green silage biomass',
                        'badge': 'Flagship Hybrid ⭐',
                        'season': 'Spring & Autumn'
                    },
                ]
            },
            {
                'category': 'Mustard Seeds',
                'category_ur': 'سرسوں و رایا کے بیج',
                'slug': 'mustard',
                'icon': 'fa-sun',
                'color': '#ea580c',
                'description': 'High oil-content Khanpuri Super, Khanpuri Raya, and Nowshera 9922 mustard seeds with aphid resistance and high per-acre oil extraction.',
                'varieties': [
                    {
                        'name': 'Khanpuri Super Raya Seed',
                        'variety_code': 'MUS-KHP-SPR',
                        'yield_potential': '28 - 36 Maunds / Acre',
                        'maturity': '100 - 110 Days',
                        'resistance': 'Aphid & Alternaria Blight Tolerant',
                        'packing': '5 Kg & 10 Kg Bag',
                        'features': 'Large dark brown seeds, 42%+ high oil recovery, uniform pod ripening and non-shattering pods',
                        'badge': 'High Oil % ⭐',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Khanpuri Raya Certified',
                        'variety_code': 'MUS-KHP-RYA',
                        'yield_potential': '26 - 34 Maunds / Acre',
                        'maturity': '105 - 115 Days',
                        'resistance': 'Frost & Drought Tolerant',
                        'packing': '5 Kg & 10 Kg Bag',
                        'features': 'Traditional high-vigor selection for Southern Punjab & Sindh, heavy siliqua density, bold grain',
                        'badge': 'Farmer Choice',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Nowshera-9922 Golden Mustard',
                        'variety_code': 'MUS-NOW-9922',
                        'yield_potential': '30 - 38 Maunds / Acre',
                        'maturity': '98 - 105 Days',
                        'resistance': 'White Rust & Aphid Resistant',
                        'packing': '5 Kg & 10 Kg Bag',
                        'features': 'Proprietary golden mustard selection; rich edible oil recovery, early maturity allowing timely wheat/cotton rotation',
                        'badge': 'Nowshera Special ⭐',
                        'season': 'Rabi (Winter)'
                    },
                ]
            }
        ]

        published_feedback = WebsiteFeedback.objects.filter(status='Published')
        average_rating = published_feedback.aggregate(avg=Avg('rating'))['avg']

        context = {
            'company': company,
            'active_db_seeds': active_db_seeds,
            'crop_types': crop_types,
            'catalog': catalog,
            'published_feedback': published_feedback[:6],
            'feedback_count': published_feedback.count(),
            'feedback_average': round(average_rating, 1) if average_rating else None,
            'feedback_full_stars': range(int(round(average_rating))) if average_rating else range(0),
            'feedback_empty_stars': range(5 - int(round(average_rating))) if average_rating else range(0),
        }
        return render(request, self.template_name, context)

    def post(self, request):
        name = request.POST.get('name', '').strip()
        phone = request.POST.get('phone', '').strip()
        crop_interest = request.POST.get('crop_interest', '').strip()
        quantity = request.POST.get('quantity', '').strip()
        message = request.POST.get('message', '').strip()

        # Save inquiry into database
        if name or phone or crop_interest:
            WebsiteInquiry.objects.create(
                name=name or 'Valued Customer',
                phone=phone or '-',
                crop_interest=crop_interest or 'General Seed Inquiry',
                quantity=quantity,
                message=message,
                status='New'
            )

        messages.success(
            request,
            f"Thank you, {name or 'Valued Customer'}! Your seed inquiry for '{crop_interest or 'Nowshera Seeds'}' has been received. "
            f"Our agricultural sales desk will contact you at {phone or 'your number'} shortly."
        )
        return redirect('dashboard:website')


class InquiryListView(LoginRequiredMixin, View):
    """Admin / Staff view in portal to track, manage, filter, and export website seed inquiries."""
    template_name = 'dashboard/inquiry_list.html'

    def get(self, request):
        query = request.GET.get('q', '').strip()
        status_filter = request.GET.get('status', '').strip()
        export_fmt = request.GET.get('export', '').strip()

        inquiries = WebsiteInquiry.objects.all()

        if query:
            inquiries = inquiries.filter(
                Q(inquiry_no__icontains=query) |
                Q(name__icontains=query) |
                Q(phone__icontains=query) |
                Q(crop_interest__icontains=query) |
                Q(message__icontains=query)
            )

        if status_filter and status_filter != 'All':
            inquiries = inquiries.filter(status=status_filter)

        # ── Export as Excel (.xlsx) ──
        if export_fmt == 'excel':
            from apps.reports.excel_generator import render_to_excel
            headers = [
                'Inquiry #', 'Date & Time', 'Farmer / Buyer Name', 
                'Contact Phone', 'Seed Variety of Interest', 'Est. Quantity', 
                'Status', 'Message / Delivery City', 'Internal Follow-up Notes'
            ]
            rows = []
            for inq in inquiries:
                rows.append([
                    inq.inquiry_no,
                    inq.created_at.strftime('%Y-%m-%d %H:%M'),
                    inq.name,
                    inq.phone,
                    inq.crop_interest,
                    inq.quantity or '-',
                    inq.get_status_display(),
                    inq.message or '-',
                    inq.internal_notes or '-'
                ])
            return render_to_excel(
                f"website_inquiries_{timezone.now().strftime('%Y%m%d_%H%M')}.xlsx",
                "SeedInquiries",
                headers,
                rows
            )

        # ── Export as PDF Document ──
        elif export_fmt == 'pdf':
            from apps.reports.pdf_generator import render_to_pdf
            headers = ['Inquiry #', 'Date', 'Farmer Name', 'Phone', 'Seed Variety', 'Quantity', 'Status']
            rows = []
            for inq in inquiries:
                rows.append([
                    inq.inquiry_no,
                    inq.created_at.strftime('%Y-%m-%d'),
                    inq.name[:18],
                    inq.phone,
                    inq.crop_interest[:22],
                    (inq.quantity or '-')[:12],
                    inq.status
                ])
            return render_to_pdf(
                f"website_inquiries_{timezone.now().strftime('%Y%m%d_%H%M')}.pdf",
                "Nowshera Seeds - Farmer & Website Inquiries Report",
                headers,
                rows
            )

        # KPI Counters
        all_count = WebsiteInquiry.objects.count()
        new_count = WebsiteInquiry.objects.filter(status='New').count()
        contacted_count = WebsiteInquiry.objects.filter(status='Contacted').count()
        converted_count = WebsiteInquiry.objects.filter(status='Converted').count()
        closed_count = WebsiteInquiry.objects.filter(status='Closed').count()

        context = {
            'inquiries': inquiries,
            'query': query,
            'status_filter': status_filter,
            'all_count': all_count,
            'new_count': new_count,
            'contacted_count': contacted_count,
            'converted_count': converted_count,
            'closed_count': closed_count,
            'status_choices': WebsiteInquiry.STATUS_CHOICES,
        }
        return render(request, self.template_name, context)


class WebsiteFeedbackCreateView(View):
    """Stores customer feedback submitted from the public website.

    Feedback is moderated: it is only displayed once a staff member marks it
    as Published inside the ERP.
    """

    def post(self, request):
        base_url = reverse('website')
        feedback_anchor = base_url + '#feedback-form'

        # Honeypot: real customers never fill this hidden field.
        if request.POST.get('company_website'):
            return redirect(feedback_anchor)

        name = (request.POST.get('name') or '').strip()[:200]
        message = (request.POST.get('message') or '').strip()[:2000]
        phone = (request.POST.get('phone') or '').strip()[:50]
        district = (request.POST.get('district') or '').strip()[:120]
        crop_interest = (request.POST.get('crop_interest') or '').strip()[:200]

        try:
            rating = int(request.POST.get('rating') or 5)
        except (TypeError, ValueError):
            rating = 5
        rating = min(5, max(1, rating))

        if not name or len(message) < 10:
            return redirect(base_url + '?feedback=incomplete#feedback-form')

        # Light throttle to discourage spam bursts.
        now_ts = int(timezone.now().timestamp())
        last_ts = request.session.get('last_feedback_ts')
        if last_ts and now_ts - int(last_ts) < 20:
            return redirect(base_url + '?feedback=slow#feedback-form')

        WebsiteFeedback.objects.create(
            name=name,
            phone=phone,
            district=district,
            crop_interest=crop_interest,
            rating=rating,
            message=message,
            status='New',
        )
        request.session['last_feedback_ts'] = now_ts

        return redirect(base_url + '?feedback=thanks#feedback-form')


class FeedbackListView(LoginRequiredMixin, View):
    """Staff view to review, publish, hide and delete website feedback."""

    template_name = 'dashboard/feedback_list.html'

    def get(self, request):
        query = request.GET.get('q', '').strip()
        status_filter = request.GET.get('status', '').strip()

        feedback_items = WebsiteFeedback.objects.all()

        if query:
            feedback_items = feedback_items.filter(
                Q(feedback_no__icontains=query) |
                Q(name__icontains=query) |
                Q(district__icontains=query) |
                Q(crop_interest__icontains=query) |
                Q(message__icontains=query)
            )

        if status_filter and status_filter != 'All':
            feedback_items = feedback_items.filter(status=status_filter)

        context = {
            'feedback_items': feedback_items,
            'query': query,
            'status_filter': status_filter,
            'status_choices': WebsiteFeedback.STATUS_CHOICES,
            'all_count': WebsiteFeedback.objects.count(),
            'new_count': WebsiteFeedback.objects.filter(status='New').count(),
            'published_count': WebsiteFeedback.objects.filter(status='Published').count(),
            'hidden_count': WebsiteFeedback.objects.filter(status='Hidden').count(),
        }
        return render(request, self.template_name, context)


class FeedbackUpdateStatusView(LoginRequiredMixin, View):
    """Publishes, hides or resets a feedback entry."""

    def post(self, request, pk):
        item = get_object_or_404(WebsiteFeedback, pk=pk)
        new_status = request.POST.get('status', item.status).strip()

        if new_status in dict(WebsiteFeedback.STATUS_CHOICES):
            item.status = new_status
            item.save(update_fields=['status', 'updated_at'])
            messages.success(
                request,
                f"Feedback {item.feedback_no} is now '{item.get_status_display()}'."
            )
        else:
            messages.error(request, "Invalid feedback status.")
        return redirect('dashboard:feedback_list')


class FeedbackDeleteView(LoginRequiredMixin, View):
    """Deletes a feedback entry permanently (administrators only)."""

    def post(self, request, pk):
        if not request.user.is_admin():
            raise PermissionDenied
        item = get_object_or_404(WebsiteFeedback, pk=pk)
        feedback_no = item.feedback_no
        item.delete()
        messages.info(request, f"Feedback {feedback_no} has been deleted.")
        return redirect('dashboard:feedback_list')


class InquiryUpdateStatusView(LoginRequiredMixin, View):
    """Updates the status and internal follow-up notes for an inquiry."""
    def post(self, request, pk):
        inquiry = get_object_or_404(WebsiteInquiry, pk=pk)
        new_status = request.POST.get('status', inquiry.status).strip()
        internal_notes = request.POST.get('internal_notes', inquiry.internal_notes or '').strip()

        if new_status in dict(WebsiteInquiry.STATUS_CHOICES):
            inquiry.status = new_status
        inquiry.internal_notes = internal_notes
        inquiry.save()

        messages.success(request, f"Inquiry {inquiry.inquiry_no} status updated to '{inquiry.get_status_display()}'.")
        return redirect('dashboard:inquiry_list')


class InquiryDeleteView(LoginRequiredMixin, View):
    """Deletes a website inquiry from the portal."""
    def post(self, request, pk):
        inquiry = get_object_or_404(WebsiteInquiry, pk=pk)
        inq_no = inquiry.inquiry_no
        inquiry.delete()
        messages.info(request, f"Inquiry {inq_no} has been deleted.")
        return redirect('dashboard:inquiry_list')



