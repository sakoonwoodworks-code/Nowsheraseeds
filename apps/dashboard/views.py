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
        active_db_seeds = Seed.objects.filter(status='Active').select_related('crop_type', 'category', 'brand')
        crop_types = CropType.objects.all()

        # Comprehensive seeds catalog covering seeds of ALL types
        catalog = [
            {
                'category': 'Wheat Seeds',
                'category_ur': 'گندم کے تصدیق شدہ بیج',
                'slug': 'wheat',
                'icon': 'fa-wheat-awn',
                'color': '#059669',
                'description': 'High-tillering, rust-immune certified wheat varieties engineered for bumper grain weight and climate resilience across Punjab and Sindh.',
                'varieties': [
                    {
                        'name': 'Akbar-2019 Certified',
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
                        'name': 'Faisalabad-2008 Certified',
                        'variety_code': 'WHT-FSD-08',
                        'yield_potential': '60 - 66 Maunds / Acre',
                        'maturity': '130 - 135 Days',
                        'resistance': 'Stem, Leaf & Yellow Rust Resistant',
                        'packing': '50 Kg Bag',
                        'features': 'Highly adapted across all agro-ecological zones of South Punjab',
                        'badge': 'Farmer Choice',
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
                        'badge': 'High Yield',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Ghazi-2019 Certified',
                        'variety_code': 'WHT-GHZ-19',
                        'yield_potential': '58 - 65 Maunds / Acre',
                        'maturity': '122 - 126 Days',
                        'resistance': 'Broad Spectrum Disease Resistance',
                        'packing': '50 Kg Bag',
                        'features': 'Early maturity ideal for cotton-wheat and sugarcane rotations',
                        'badge': 'Early Harvest',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Subhani-21 Certified',
                        'variety_code': 'WHT-SBH-21',
                        'yield_potential': '66 - 72 Maunds / Acre',
                        'maturity': '126 - 130 Days',
                        'resistance': 'UG99 & Modern Rust Strains Immune',
                        'packing': '50 Kg Bag',
                        'features': 'Vigorous tillering (8-12 tillers/plant), dense heavy spikes',
                        'badge': 'New Release',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Fakhar-e-Bhakkar Certified',
                        'variety_code': 'WHT-FKB-20',
                        'yield_potential': '60 - 66 Maunds / Acre',
                        'maturity': '124 - 128 Days',
                        'resistance': 'Drought & Heat Stress Tolerant',
                        'packing': '50 Kg Bag',
                        'features': 'Engineered for sandy loam and lower water consumption zones',
                        'badge': 'Drought Hardy',
                        'season': 'Rabi (Winter)'
                    },
                ]
            },
            {
                'category': 'Cotton Seeds',
                'category_ur': 'کپاس کے بیج (بی ٹی و ہائبرڈ)',
                'slug': 'cotton',
                'icon': 'fa-cloud',
                'color': '#2563eb',
                'description': 'Premium BT and Non-BT hybrid cotton varieties with high boll retention, CLCuV disease tolerance, and superior spinning micronaire.',
                'varieties': [
                    {
                        'name': 'BS-15 BT Cotton Hybrid',
                        'variety_code': 'COT-BS15-BT',
                        'yield_potential': '45 - 55 Maunds / Acre',
                        'maturity': '140 - 150 Days',
                        'resistance': 'Extreme CLCuV & Sucking Pest Tolerance',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Heavy individual boll weight (4.2g), erect plant architecture',
                        'badge': 'Mega Variety ⭐',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'SS-32 BT Triple Gene',
                        'variety_code': 'COT-SS32-TG',
                        'yield_potential': '48 - 58 Maunds / Acre',
                        'maturity': '135 - 145 Days',
                        'resistance': 'Pink Bollworm & Armyworm Defense',
                        'packing': '10 Kg Bag',
                        'features': 'High ginning outturn (GOT 41.5%), premium fiber length (29mm)',
                        'badge': 'High GOT',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'IUB-13 Certified Cotton',
                        'variety_code': 'COT-IUB-13',
                        'yield_potential': '42 - 50 Maunds / Acre',
                        'maturity': '140 - 148 Days',
                        'resistance': 'Heat Stress & Whitefly Resilient',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Broad adaptation in Rahim Yar Khan and South Punjab soils',
                        'badge': 'Proven Performer',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'MNH-886 Certified Cotton',
                        'variety_code': 'COT-MNH-886',
                        'yield_potential': '40 - 48 Maunds / Acre',
                        'maturity': '145 - 152 Days',
                        'resistance': 'Leaf Curl Virus Resistance',
                        'packing': '10 Kg Bag',
                        'features': 'Superior tensile strength, consistent staple length',
                        'badge': 'Spinning Grade',
                        'season': 'Kharif (Summer)'
                    },
                ]
            },
            {
                'category': 'Rice / Paddy Seeds',
                'category_ur': 'دھان / چاول کے بیج',
                'slug': 'rice',
                'icon': 'fa-bowl-rice',
                'color': '#0d9488',
                'description': 'Aromatic extra-long grain Basmati and heavy-yielding coarse paddy seeds with high head-rice milling recovery.',
                'varieties': [
                    {
                        'name': 'Super Kernel Basmati Seed',
                        'variety_code': 'RCE-SKB-01',
                        'yield_potential': '45 - 52 Maunds / Acre',
                        'maturity': '115 - 120 Days',
                        'resistance': 'Lodging & Blast Tolerant',
                        'packing': '20 Kg Bag & 40 Kg Bag',
                        'features': 'Exquisite natural aroma, 2.5x post-cooking elongation index',
                        'badge': 'Export Quality ⭐',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Kainat 1121 Extra Long Basmati',
                        'variety_code': 'RCE-1121-KN',
                        'yield_potential': '52 - 60 Maunds / Acre',
                        'maturity': '120 - 125 Days',
                        'resistance': 'Bacterial Leaf Blight Resistant',
                        'packing': '20 Kg Bag & 40 Kg Bag',
                        'features': 'World-renowned 8.4mm raw grain length, pristine pearly finish',
                        'badge': 'Global Choice',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Basmati 515 Certified',
                        'variety_code': 'RCE-B515-01',
                        'yield_potential': '48 - 55 Maunds / Acre',
                        'maturity': '110 - 115 Days',
                        'resistance': 'Brown Plant Hopper Tolerant',
                        'packing': '20 Kg Bag',
                        'features': 'Shorter growth duration, exceptional aroma and soft chew',
                        'badge': 'Early Maturing',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Chenab Basmati Certified',
                        'variety_code': 'RCE-CHB-01',
                        'yield_potential': '50 - 58 Maunds / Acre',
                        'maturity': '118 - 122 Days',
                        'resistance': 'Cold & Salinity Tolerant',
                        'packing': '20 Kg Bag',
                        'features': 'Robust plant stem, high milling percentage without grain breakage',
                        'badge': 'High Recovery',
                        'season': 'Kharif (Summer)'
                    },
                ]
            },
            {
                'category': 'Corn & Maize Hybrids',
                'category_ur': 'مکئی کے ہائبرڈ بیج',
                'slug': 'maize',
                'icon': 'fa-cubes-stacked',
                'color': '#d97706',
                'description': 'Superior hybrid corn for dual-purpose grain and green silage, producing uniform deep cobs and exceptional starch content.',
                'varieties': [
                    {
                        'name': 'YH-1898 Yellow Hybrid Maize',
                        'variety_code': 'COR-YH1898',
                        'yield_potential': '110 - 130 Maunds / Acre',
                        'maturity': '105 - 110 Days',
                        'resistance': 'Heat Stress & Northern Leaf Blight Tolerant',
                        'packing': '20 Kg Bag & 50 Kg Bag',
                        'features': '14-16 kernel rows per cob, deep orange flint grain, stay-green trait',
                        'badge': 'Bumper Yield ⭐',
                        'season': 'Spring & Autumn'
                    },
                    {
                        'name': 'Nowshera Prime Silage Corn',
                        'variety_code': 'COR-SIL-PRM',
                        'yield_potential': '550 - 650 Maunds Green Silage',
                        'maturity': '80 - 85 Days',
                        'resistance': 'Stalk Rot & Lodging Immune',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Juicy sweet stalks, high digestible fiber, preferred by dairy farms',
                        'badge': 'Dairy Choice',
                        'season': 'Spring & Autumn'
                    },
                    {
                        'name': 'Sweet Corn Hybrid F1',
                        'variety_code': 'COR-SWT-F1',
                        'yield_potential': '90 - 105 Maunds / Acre',
                        'maturity': '75 - 80 Days',
                        'resistance': 'Common Smut Resistant',
                        'packing': '5 Kg & 10 Kg Bag',
                        'features': 'Ultra-sweet tender kernels for commercial and fresh food processing',
                        'badge': 'Premium Grade',
                        'season': 'Spring & Autumn'
                    },
                ]
            },
            {
                'category': 'Oilseeds & Sunflower',
                'category_ur': 'روغنی اجناس و سورج مکھی',
                'slug': 'oilseeds',
                'icon': 'fa-sun',
                'color': '#ea580c',
                'description': 'High oil-content sunflower, canola, and sesame seeds with thick sturdy stalks, heat endurance, and uniform head flowering.',
                'varieties': [
                    {
                        'name': 'Hysun-33 Hybrid Sunflower',
                        'variety_code': 'SUN-HY33-01',
                        'yield_potential': '30 - 38 Maunds / Acre',
                        'maturity': '95 - 105 Days',
                        'resistance': 'Sclerotinia & Lodging Immune',
                        'packing': '2 Kg Pack & 5 Kg Pack',
                        'features': '42 - 45% premium edible oil yield, heavy convex center filling',
                        'badge': 'Highest Oil % ⭐',
                        'season': 'Spring & Zaid Rabi'
                    },
                    {
                        'name': 'AG-Sun 5264 Hybrid',
                        'variety_code': 'SUN-AG5264',
                        'yield_potential': '28 - 35 Maunds / Acre',
                        'maturity': '90 - 100 Days',
                        'resistance': 'Rust & Powdery Mildew Tolerant',
                        'packing': '2 Kg Pack & 5 Kg Pack',
                        'features': 'Uniform plant height, early harvesting, drought tolerant',
                        'badge': 'Reliable Harvest',
                        'season': 'Spring & Zaid Rabi'
                    },
                    {
                        'name': 'Super Raya & Canola Seed',
                        'variety_code': 'OIL-CNL-SPR',
                        'yield_potential': '24 - 30 Maunds / Acre',
                        'maturity': '105 - 115 Days',
                        'resistance': 'Alternaria Blight & Aphid Tolerant',
                        'packing': '5 Kg & 10 Kg Bag',
                        'features': 'Low erucic acid, high clear cooking oil recovery',
                        'badge': 'Winter Crop',
                        'season': 'Rabi (Winter)'
                    },
                ]
            },
            {
                'category': 'Pulses & Legumes',
                'category_ur': 'دالیں اور چنا',
                'slug': 'pulses',
                'icon': 'fa-seedling',
                'color': '#475569',
                'description': 'Certified drought-tolerant chickpeas, moong, and mash seeds that enrich soil nitrogen while delivering peak market prices.',
                'varieties': [
                    {
                        'name': 'Bittal-98 Desi Chickpea (Chana)',
                        'variety_code': 'PLS-BTL-98',
                        'yield_potential': '26 - 34 Maunds / Acre',
                        'maturity': '135 - 140 Days',
                        'resistance': 'Ascochyta Blight & Fusarium Wilt Resistant',
                        'packing': '25 Kg Bag & 50 Kg Bag',
                        'features': 'Bold brown grain, ideal for Thal, Cholistan and canal irrigated lands',
                        'badge': 'Cholistan Hero ⭐',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'Niab Mung 2016 (Moong)',
                        'variety_code': 'PLS-MNG-16',
                        'yield_potential': '18 - 25 Maunds / Acre',
                        'maturity': '65 - 70 Days',
                        'resistance': 'Mungbean Yellow Mosaic Virus (MYMV) Immune',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Synchronized pod maturity, suitable as catch-crop after wheat',
                        'badge': 'Short Duration',
                        'season': 'Kharif & Zaid Rabi'
                    },
                    {
                        'name': 'Mash 97 Certified Seed',
                        'variety_code': 'PLS-MSH-97',
                        'yield_potential': '15 - 20 Maunds / Acre',
                        'maturity': '80 - 85 Days',
                        'resistance': 'Cercospora Leaf Spot Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Rich black lustrous grains, high protein concentration',
                        'badge': 'Soil Enhancer',
                        'season': 'Kharif (Summer)'
                    },
                ]
            },
            {
                'category': 'Fodder & Vegetables',
                'category_ur': 'چارہ جات و سبزیاں',
                'slug': 'fodder',
                'icon': 'fa-leaf',
                'color': '#16a34a',
                'description': 'Nutrient-rich, multi-cut forage and high-germination hybrid vegetable seeds tested for fast regrowth and dense biomass.',
                'varieties': [
                    {
                        'name': 'Berseem Super King (Egyptian Clover)',
                        'variety_code': 'FOD-BRS-KG',
                        'yield_potential': '6 - 7 Heavy Vigorous Cuts',
                        'maturity': 'Multi-Cut Winter',
                        'resistance': 'Root Rot & Cold Tolerant',
                        'packing': '10 Kg Bag & 20 Kg Bag',
                        'features': 'Soft palatable leaves, 20% crude protein, boosts cattle milk yield',
                        'badge': 'Dairy King ⭐',
                        'season': 'Rabi (Winter)'
                    },
                    {
                        'name': 'SSG Sorghum-Sudan Grass Hybrid',
                        'variety_code': 'FOD-SSG-HYB',
                        'yield_potential': '4 - 5 Fast Summer Cuts',
                        'maturity': 'Multi-Cut Summer',
                        'resistance': 'Extreme Heat & Drought Resilient',
                        'packing': '20 Kg Bag & 40 Kg Bag',
                        'features': 'Grows up to 8 feet in 45 days, juicy thin sweet stems',
                        'badge': 'Rapid Regrowth',
                        'season': 'Kharif (Summer)'
                    },
                    {
                        'name': 'Commercial Hybrid Vegetable Seeds',
                        'variety_code': 'VEG-HYB-SEL',
                        'yield_potential': 'Commercial Peak Yield',
                        'maturity': 'Variety Specific',
                        'resistance': 'Tolerant to Local Pests & Viral Strains',
                        'packing': 'Tins (50g - 500g) & Foil Packs',
                        'features': 'Tomato F1, Onion Red Super, Hot Chilli F1, Okra Lady Finger, Peas',
                        'badge': 'High Germination',
                        'season': 'All Seasons'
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



