import csv
import json
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.views.generic import ListView, DetailView, View, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.db import models
from django.utils.dateparse import parse_date

from .models import (
    TradingAccount, Deposit, Withdrawal, Trade,
    TradingSalesInvoice, TradingSalesItem,
    TradingPurchaseInvoice, TradingPurchaseItem,
    TradingGatePass
)
from .forms import (
    TradingAccountForm, DepositForm, WithdrawalForm, TradeForm,
    TradingSalesInvoiceForm, TradingPurchaseInvoiceForm, TradingGatePassForm
)
from .services import calculate_trading_stats
from .report_utils import (
    get_trading_report_context,
    export_trading_report_excel,
    export_trading_report_pdf,
)
from apps.accounts.views import log_activity, AdminRequiredMixin
from apps.reports.excel_generator import render_to_excel
from apps.reports.pdf_generator import render_to_pdf


class TradingAccessRequiredMixin(UserPassesTestMixin):
    """Protects Trading views — user must have trading access or be superuser."""
    def test_func(self):
        user = self.request.user
        return user.is_authenticated and (user.is_superuser or user.has_trading_access())

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return redirect('accounts:login')
        messages.error(self.request, "Access Denied: You do not have permission to access the Trading Management System.")
        if getattr(self.request.user, 'has_seed_access', lambda: True)():
            return redirect('dashboard:home')
        return redirect('accounts:login')


class TradingDashboardView(LoginRequiredMixin, TradingAccessRequiredMixin, View):
    template_name = 'trading/dashboard.html'

    def get(self, request):
        stats = calculate_trading_stats()
        accounts = TradingAccount.objects.filter(is_active=True)[:6]
        recent_trades = Trade.objects.select_related('account').all()[:6]
        recent_sales = TradingSalesInvoice.objects.all()[:5]
        recent_purchases = TradingPurchaseInvoice.objects.all()[:5]
        recent_gatepasses = TradingGatePass.objects.all()[:5]

        # Monthly performance chart data
        trades = Trade.objects.filter(status='Closed').order_by('trade_date')
        monthly_map = {}
        for t in trades:
            m_key = t.trade_date.strftime('%Y-%m')
            monthly_map[m_key] = monthly_map.get(m_key, Decimal('0.00')) + t.net_profit

        chart_labels = list(monthly_map.keys())[-12:]
        chart_data = [float(monthly_map[k]) for k in chart_labels]

        context = {
            'stats': stats,
            'accounts': accounts,
            'recent_trades': recent_trades,
            'recent_sales': recent_sales,
            'recent_purchases': recent_purchases,
            'recent_gatepasses': recent_gatepasses,
            'chart_labels_json': json.dumps(chart_labels),
            'chart_data_json': json.dumps(chart_data),
        }
        return render(request, self.template_name, context)


class TradingAccountListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = TradingAccount
    template_name = 'trading/account_list.html'
    context_object_name = 'accounts'

    def get_queryset(self):
        qs = TradingAccount.objects.all()
        q = self.request.GET.get('q')
        if q:
            qs = qs.filter(name__icontains=q) | qs.filter(broker_name__icontains=q) | qs.filter(account_number__icontains=q)
        return qs.order_by('-id')


class TradingAccountCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = TradingAccount
    form_class = TradingAccountForm
    template_name = 'trading/account_form.html'
    success_url = reverse_lazy('trading:account_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        self.object.recalculate_financials()
        log_activity(self.request.user, 'CREATE', 'Trading', f"Created Trading Account {self.object.name} (#{self.object.account_number})", self.request)
        messages.success(self.request, f"Trading Account '{self.object.name}' created successfully!")
        return response


class TradingAccountUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = TradingAccount
    form_class = TradingAccountForm
    template_name = 'trading/account_form.html'
    success_url = reverse_lazy('trading:account_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        self.object.recalculate_financials()
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Trading Account {self.object.name}", self.request)
        messages.success(self.request, f"Trading Account '{self.object.name}' updated successfully!")
        return response


class TradingAccountDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TradingAccount
    template_name = 'trading/account_confirm_delete.html'
    success_url = reverse_lazy('trading:account_list')

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        log_activity(request.user, 'DELETE', 'Trading', f"Deleted Trading Account {obj.name}", request)
        messages.success(request, f"Trading Account '{obj.name}' deleted.")
        return super().delete(request, *args, **kwargs)


class TradingAccountDetailView(LoginRequiredMixin, TradingAccessRequiredMixin, DetailView):
    model = TradingAccount
    template_name = 'trading/account_detail.html'
    context_object_name = 'account'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        acc = self.object
        acc.recalculate_financials()
        stats = calculate_trading_stats(account_id=acc.id)
        trades = acc.trades.all()[:15]
        deposits = acc.deposits.all()[:10]
        withdrawals = acc.withdrawals.all()[:10]
        context['stats'] = stats
        context['trades'] = trades
        context['deposits'] = deposits
        context['withdrawals'] = withdrawals
        return context


class TradingAccountToggleView(LoginRequiredMixin, TradingAccessRequiredMixin, View):
    def post(self, request, pk):
        acc = get_object_or_404(TradingAccount, pk=pk)
        acc.is_active = not acc.is_active
        acc.save()
        status_name = "Activated" if acc.is_active else "Deactivated"
        log_activity(request.user, 'UPDATE', 'Trading', f"{status_name} Trading Account {acc.name}", request)
        messages.info(request, f"Account '{acc.name}' has been {status_name}.")
        return redirect('trading:account_list')


# ---------------------------------------------------------------------------
# DEPOSITS VIEWS
# ---------------------------------------------------------------------------
class DepositListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = Deposit
    template_name = 'trading/deposit_list.html'
    context_object_name = 'deposits'
    paginate_by = 20

    def get_queryset(self):
        qs = Deposit.objects.select_related('account').all()
        acc_id = self.request.GET.get('account')
        if acc_id:
            qs = qs.filter(account_id=acc_id)
        return qs.order_by('-deposit_date', '-id')


class DepositCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = Deposit
    form_class = DepositForm
    template_name = 'trading/deposit_form.html'
    success_url = reverse_lazy('trading:deposit_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_activity(self.request.user, 'CREATE', 'Trading', f"Added Deposit {self.object.currency} {self.object.amount} to {self.object.account.name}", self.request)
        messages.success(self.request, f"Deposit of {self.object.currency} {self.object.amount:,.2f} recorded successfully!")
        return response


class DepositUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = Deposit
    form_class = DepositForm
    template_name = 'trading/deposit_form.html'
    success_url = reverse_lazy('trading:deposit_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Deposit #{self.object.id}", self.request)
        messages.success(self.request, "Deposit updated successfully!")
        return response


class DepositDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Deposit
    template_name = 'trading/deposit_confirm_delete.html'
    success_url = reverse_lazy('trading:deposit_list')

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        log_activity(request.user, 'DELETE', 'Trading', f"Deleted Deposit {obj.amount} for {obj.account.name}", request)
        messages.success(request, f"Deposit deleted successfully.")
        return super().delete(request, *args, **kwargs)


# ---------------------------------------------------------------------------
# WITHDRAWALS VIEWS
# ---------------------------------------------------------------------------
class WithdrawalListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = Withdrawal
    template_name = 'trading/withdrawal_list.html'
    context_object_name = 'withdrawals'
    paginate_by = 20

    def get_queryset(self):
        qs = Withdrawal.objects.select_related('account').all()
        acc_id = self.request.GET.get('account')
        if acc_id:
            qs = qs.filter(account_id=acc_id)
        return qs.order_by('-withdrawal_date', '-id')


class WithdrawalCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = Withdrawal
    form_class = WithdrawalForm
    template_name = 'trading/withdrawal_form.html'
    success_url = reverse_lazy('trading:withdrawal_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_activity(self.request.user, 'CREATE', 'Trading', f"Added Withdrawal {self.object.currency} {self.object.amount} from {self.object.account.name}", self.request)
        messages.success(self.request, f"Withdrawal of {self.object.currency} {self.object.amount:,.2f} recorded successfully!")
        return response


class WithdrawalUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = Withdrawal
    form_class = WithdrawalForm
    template_name = 'trading/withdrawal_form.html'
    success_url = reverse_lazy('trading:withdrawal_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Withdrawal #{self.object.id}", self.request)
        messages.success(self.request, "Withdrawal updated successfully!")
        return response


class WithdrawalDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Withdrawal
    template_name = 'trading/withdrawal_confirm_delete.html'
    success_url = reverse_lazy('trading:withdrawal_list')

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        log_activity(request.user, 'DELETE', 'Trading', f"Deleted Withdrawal {obj.amount} for {obj.account.name}", request)
        messages.success(request, "Withdrawal deleted.")
        return super().delete(request, *args, **kwargs)


# ---------------------------------------------------------------------------
# TRADES VIEWS
# ---------------------------------------------------------------------------
class TradeListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = Trade
    template_name = 'trading/trade_list.html'
    context_object_name = 'trades'
    paginate_by = 25

    def get_queryset(self):
        qs = Trade.objects.select_related('account').all()
        q_acc = self.request.GET.get('account')
        q_sym = self.request.GET.get('symbol')
        q_market = self.request.GET.get('market_type')
        q_dir = self.request.GET.get('direction')
        q_status = self.request.GET.get('status')
        q_search = self.request.GET.get('q')

        if q_acc:
            qs = qs.filter(account_id=q_acc)
        if q_sym:
            qs = qs.filter(symbol__icontains=q_sym)
        if q_market:
            qs = qs.filter(market_type=q_market)
        if q_dir:
            qs = qs.filter(direction=q_dir)
        if q_status:
            qs = qs.filter(status=q_status)
        if q_search:
            qs = qs.filter(models.Q(symbol__icontains=q_search) | models.Q(strategy__icontains=q_search) | models.Q(notes__icontains=q_search))

        return qs.order_by('-trade_date', '-id')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['accounts'] = TradingAccount.objects.filter(is_active=True)
        context['stats'] = calculate_trading_stats()
        return context


class TradeCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = Trade
    form_class = TradeForm
    template_name = 'trading/trade_form.html'
    success_url = reverse_lazy('trading:trade_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_activity(self.request.user, 'CREATE', 'Trading', f"Added Trade {self.object.direction} {self.object.symbol} ({self.object.account.name})", self.request)
        messages.success(self.request, f"Trade '{self.object.direction} {self.object.symbol}' recorded successfully!")
        return response


class TradeUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = Trade
    form_class = TradeForm
    template_name = 'trading/trade_form.html'
    success_url = reverse_lazy('trading:trade_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Trade #{self.object.id} ({self.object.symbol})", self.request)
        messages.success(self.request, f"Trade '{self.object.symbol}' updated successfully!")
        return response


class TradeDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = Trade
    template_name = 'trading/trade_confirm_delete.html'
    success_url = reverse_lazy('trading:trade_list')

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        log_activity(request.user, 'DELETE', 'Trading', f"Deleted Trade #{obj.id} ({obj.symbol})", request)
        messages.success(request, f"Trade deleted.")
        return super().delete(request, *args, **kwargs)


class TradeDetailView(LoginRequiredMixin, TradingAccessRequiredMixin, DetailView):
    model = Trade
    template_name = 'trading/trade_detail.html'
    context_object_name = 'trade'


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# SEEDS TRADING SALES INVOICES VIEWS
# ---------------------------------------------------------------------------
class TradingSalesListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = TradingSalesInvoice
    template_name = 'trading/sales_list.html'
    context_object_name = 'invoices'
    paginate_by = 20

    def get_queryset(self):
        qs = TradingSalesInvoice.objects.all()
        q = self.request.GET.get('q')
        customer = self.request.GET.get('customer')
        crop = self.request.GET.get('crop')
        start_date = self.request.GET.get('start_date')
        end_date = self.request.GET.get('end_date')
        status = self.request.GET.get('status')

        if q:
            qs = qs.filter(
                models.Q(invoice_number__icontains=q) |
                models.Q(customer_name__icontains=q) |
                models.Q(phone__icontains=q) |
                models.Q(crop_name__icontains=q)
            )
        if customer:
            qs = qs.filter(customer_name__icontains=customer)
        if crop:
            qs = qs.filter(crop_name__icontains=crop)
        if start_date:
            s_date = parse_date(start_date)
            if s_date:
                qs = qs.filter(date__gte=s_date)
        if end_date:
            e_date = parse_date(end_date)
            if e_date:
                qs = qs.filter(date__lte=e_date)
        if status:
            qs = qs.filter(payment_status=status)

        return qs.order_by('-date', '-id')

    def get(self, request, *args, **kwargs):
        export_fmt = request.GET.get('export')
        if export_fmt in ('excel', 'pdf'):
            invoices = self.get_queryset()
            if export_fmt == 'excel':
                headers = ['Invoice #', 'Date', 'Customer / Buyer Party', 'Phone', 'Crop Particulars', 'Weight (Kg)', 'Rate / 40 Kg (PKR)', 'Total Amount (PKR)', 'Paid (PKR)', 'Balance (PKR)', 'Status']
                rows = [
                    [
                        s.invoice_number,
                        str(s.date),
                        s.customer_name,
                        s.phone or '-',
                        s.crop_name or 'Agricultural Crop',
                        float(s.crop_weight or 0),
                        float(s.rate_per_40kg or 0),
                        float(s.total_amount),
                        float(s.paid_amount),
                        float(s.balance_amount),
                        s.payment_status
                    ]
                    for s in invoices
                ]
                return render_to_excel("trading_sales_invoices.xlsx", "TradingSales", headers, rows)
            elif export_fmt == 'pdf':
                headers = ['Invoice #', 'Date', 'Customer', 'Crop', 'Total (PKR)', 'Paid (PKR)', 'Status']
                rows = [
                    [
                        s.invoice_number,
                        str(s.date),
                        s.customer_name[:18],
                        (s.crop_name or 'Crop')[:15],
                        f"PKR {s.total_amount:,.0f}",
                        f"PKR {s.paid_amount:,.0f}",
                        s.payment_status
                    ]
                    for s in invoices
                ]
                return render_to_pdf("trading_sales_invoices.pdf", "Mian Traders - Crop Sales Invoices", headers, rows)

        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['customers'] = (
            TradingSalesInvoice.objects.exclude(customer_name__isnull=True)
            .exclude(customer_name='')
            .values_list('customer_name', flat=True)
            .distinct()
            .order_by('customer_name')
        )
        context['crops'] = (
            TradingSalesInvoice.objects.exclude(crop_name__isnull=True)
            .exclude(crop_name='')
            .values_list('crop_name', flat=True)
            .distinct()
            .order_by('crop_name')
        )
        context['selected_customer'] = self.request.GET.get('customer', '')
        context['selected_crop'] = self.request.GET.get('crop', '')
        context['start_date'] = self.request.GET.get('start_date', '')
        context['end_date'] = self.request.GET.get('end_date', '')
        context['status'] = self.request.GET.get('status', '')
        context['q'] = self.request.GET.get('q', '')
        return context


class TradingSalesCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = TradingSalesInvoice
    form_class = TradingSalesInvoiceForm
    template_name = 'trading/sales_form.html'
    success_url = reverse_lazy('trading:sales_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_activity(self.request.user, 'CREATE', 'Trading', f"Created Seed Trading Sales Invoice {self.object.invoice_number} (Customer: {self.object.customer_name})", self.request)
        messages.success(self.request, f"Sales Invoice {self.object.invoice_number} created successfully!")
        return response


class TradingSalesUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = TradingSalesInvoice
    form_class = TradingSalesInvoiceForm
    template_name = 'trading/sales_form.html'
    success_url = reverse_lazy('trading:sales_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Seed Trading Sales Invoice {self.object.invoice_number}", self.request)
        messages.success(self.request, f"Sales Invoice {self.object.invoice_number} updated successfully!")
        return response


class TradingSalesDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TradingSalesInvoice
    template_name = 'trading/sales_confirm_delete.html'
    success_url = reverse_lazy('trading:sales_list')

    def form_valid(self, form):
        obj = self.get_object()
        log_activity(self.request.user, 'DELETE', 'Trading', f"Deleted Seed Trading Sales Invoice {obj.invoice_number}", self.request)
        messages.success(self.request, f"Sales Invoice {obj.invoice_number} deleted.")
        return super().form_valid(form)

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        return self.form_valid(self.get_form())


class TradingSalesDetailView(LoginRequiredMixin, TradingAccessRequiredMixin, DetailView):
    model = TradingSalesInvoice
    template_name = 'trading/sales_detail.html'
    context_object_name = 'invoice'


# ---------------------------------------------------------------------------
# SEEDS TRADING PURCHASE INVOICES VIEWS
# ---------------------------------------------------------------------------
class TradingPurchaseListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = TradingPurchaseInvoice
    template_name = 'trading/purchase_list.html'
    context_object_name = 'invoices'
    paginate_by = 20

    def get_queryset(self):
        qs = TradingPurchaseInvoice.objects.all()
        q = self.request.GET.get('q')
        supplier = self.request.GET.get('supplier')
        crop = self.request.GET.get('crop')
        start_date = self.request.GET.get('start_date')
        end_date = self.request.GET.get('end_date')
        status = self.request.GET.get('status')

        if q:
            qs = qs.filter(
                models.Q(invoice_number__icontains=q) |
                models.Q(supplier_name__icontains=q) |
                models.Q(phone__icontains=q) |
                models.Q(crop_name__icontains=q)
            )
        if supplier:
            qs = qs.filter(supplier_name__icontains=supplier)
        if crop:
            qs = qs.filter(crop_name__icontains=crop)
        if start_date:
            s_date = parse_date(start_date)
            if s_date:
                qs = qs.filter(date__gte=s_date)
        if end_date:
            e_date = parse_date(end_date)
            if e_date:
                qs = qs.filter(date__lte=e_date)
        if status:
            qs = qs.filter(payment_status=status)

        return qs.order_by('-date', '-id')

    def get(self, request, *args, **kwargs):
        export_fmt = request.GET.get('export')
        if export_fmt in ('excel', 'pdf'):
            invoices = self.get_queryset()
            if export_fmt == 'excel':
                headers = ['Invoice #', 'Date', 'Grower Party', 'Phone', 'Crop Particulars', 'Weight (Kg)', 'Rate / 40 Kg (PKR)', 'Total Amount (PKR)', 'Paid (PKR)', 'Balance (PKR)', 'Status']
                rows = [
                    [
                        p.invoice_number,
                        str(p.date),
                        p.supplier_name,
                        p.phone or '-',
                        p.crop_name or 'Agricultural Crop',
                        float(p.crop_weight or 0),
                        float(p.rate_per_40kg or 0),
                        float(p.total_amount),
                        float(p.paid_amount),
                        float(p.balance_amount),
                        p.payment_status
                    ]
                    for p in invoices
                ]
                return render_to_excel("trading_purchase_invoices.xlsx", "TradingPurchases", headers, rows)
            elif export_fmt == 'pdf':
                headers = ['Invoice #', 'Date', 'Grower', 'Crop', 'Total (PKR)', 'Paid (PKR)', 'Status']
                rows = [
                    [
                        p.invoice_number,
                        str(p.date),
                        p.supplier_name[:18],
                        (p.crop_name or 'Crop')[:15],
                        f"PKR {p.total_amount:,.0f}",
                        f"PKR {p.paid_amount:,.0f}",
                        p.payment_status
                    ]
                    for p in invoices
                ]
                return render_to_pdf("trading_purchase_invoices.pdf", "Mian Traders - Crop Purchase Invoices", headers, rows)

        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['suppliers'] = (
            TradingPurchaseInvoice.objects.exclude(supplier_name__isnull=True)
            .exclude(supplier_name='')
            .values_list('supplier_name', flat=True)
            .distinct()
            .order_by('supplier_name')
        )
        context['crops'] = (
            TradingPurchaseInvoice.objects.exclude(crop_name__isnull=True)
            .exclude(crop_name='')
            .values_list('crop_name', flat=True)
            .distinct()
            .order_by('crop_name')
        )
        context['selected_supplier'] = self.request.GET.get('supplier', '')
        context['selected_crop'] = self.request.GET.get('crop', '')
        context['start_date'] = self.request.GET.get('start_date', '')
        context['end_date'] = self.request.GET.get('end_date', '')
        context['status'] = self.request.GET.get('status', '')
        context['q'] = self.request.GET.get('q', '')
        return context


class TradingPurchaseCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = TradingPurchaseInvoice
    form_class = TradingPurchaseInvoiceForm
    template_name = 'trading/purchase_form.html'
    success_url = reverse_lazy('trading:purchase_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_activity(self.request.user, 'CREATE', 'Trading', f"Created Seed Trading Purchase Invoice {self.object.invoice_number} (Grower: {self.object.supplier_name})", self.request)
        messages.success(self.request, f"Purchase Invoice {self.object.invoice_number} created successfully!")
        return response


class TradingPurchaseUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = TradingPurchaseInvoice
    form_class = TradingPurchaseInvoiceForm
    template_name = 'trading/purchase_form.html'
    success_url = reverse_lazy('trading:purchase_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Seed Trading Purchase Invoice {self.object.invoice_number}", self.request)
        messages.success(self.request, f"Purchase Invoice {self.object.invoice_number} updated successfully!")
        return response


class TradingPurchaseDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TradingPurchaseInvoice
    template_name = 'trading/purchase_confirm_delete.html'
    success_url = reverse_lazy('trading:purchase_list')

    def form_valid(self, form):
        obj = self.get_object()
        log_activity(self.request.user, 'DELETE', 'Trading', f"Deleted Seed Trading Purchase Invoice {obj.invoice_number}", self.request)
        messages.success(self.request, f"Purchase Invoice {obj.invoice_number} deleted.")
        return super().form_valid(form)

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        return self.form_valid(self.get_form())


class TradingPurchaseDetailView(LoginRequiredMixin, TradingAccessRequiredMixin, DetailView):
    model = TradingPurchaseInvoice
    template_name = 'trading/purchase_detail.html'
    context_object_name = 'invoice'


# ---------------------------------------------------------------------------
# SEEDS TRADING GATE PASS VIEWS
# ---------------------------------------------------------------------------
class TradingGatePassListView(LoginRequiredMixin, TradingAccessRequiredMixin, ListView):
    model = TradingGatePass
    template_name = 'trading/gatepass_list.html'
    context_object_name = 'passes'
    paginate_by = 20

    def get_queryset(self):
        qs = TradingGatePass.objects.all()
        q = self.request.GET.get('q')
        pass_type = self.request.GET.get('pass_type')
        if q:
            qs = qs.filter(models.Q(pass_number__icontains=q) | models.Q(vehicle_no__icontains=q) | models.Q(party_name__icontains=q) | models.Q(seed_item__icontains=q))
        if pass_type:
            qs = qs.filter(pass_type=pass_type)
        return qs.order_by('-date', '-id')


class TradingGatePassCreateView(LoginRequiredMixin, TradingAccessRequiredMixin, CreateView):
    model = TradingGatePass
    form_class = TradingGatePassForm
    template_name = 'trading/gatepass_form.html'
    success_url = reverse_lazy('trading:gatepass_list')

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        log_activity(self.request.user, 'CREATE', 'Trading', f"Created Seed Trading Gate Pass {self.object.pass_number} ({self.object.pass_type})", self.request)
        messages.success(self.request, f"Gate Pass {self.object.pass_number} created successfully!")
        return response


class TradingGatePassUpdateView(LoginRequiredMixin, TradingAccessRequiredMixin, UpdateView):
    model = TradingGatePass
    form_class = TradingGatePassForm
    template_name = 'trading/gatepass_form.html'
    success_url = reverse_lazy('trading:gatepass_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request.user, 'UPDATE', 'Trading', f"Updated Seed Trading Gate Pass {self.object.pass_number}", self.request)
        messages.success(self.request, f"Gate Pass {self.object.pass_number} updated successfully!")
        return response


class TradingGatePassDeleteView(LoginRequiredMixin, TradingAccessRequiredMixin, AdminRequiredMixin, DeleteView):
    model = TradingGatePass
    template_name = 'trading/gatepass_confirm_delete.html'
    success_url = reverse_lazy('trading:gatepass_list')

    def form_valid(self, form):
        obj = self.get_object()
        log_activity(self.request.user, 'DELETE', 'Trading', f"Deleted Seed Trading Gate Pass {obj.pass_number}", self.request)
        messages.success(request, f"Gate Pass {obj.pass_number} deleted.")
        return super().form_valid(form)

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        return self.form_valid(self.get_form())


class TradingGatePassDetailView(LoginRequiredMixin, TradingAccessRequiredMixin, DetailView):
    model = TradingGatePass
    template_name = 'trading/gatepass_detail.html'
    context_object_name = 'gatepass'


# ---------------------------------------------------------------------------
# REPORTS & EXPORT VIEWS
# ---------------------------------------------------------------------------
class TradingReportsView(LoginRequiredMixin, TradingAccessRequiredMixin, View):
    template_name = 'trading/reports.html'

    def get(self, request):
        context = get_trading_report_context(request)
        export_fmt = request.GET.get('export', '').strip().lower()
        export_section = request.GET.get('export_section', '').strip().lower() or None

        if export_fmt == 'excel':
            log_activity(
                request.user,
                'EXPORT',
                'Trading',
                f"Exported Trading Report ({export_section or context['report_type']}) to Excel",
                request,
            )
            return export_trading_report_excel(context, section=export_section)
        if export_fmt == 'pdf':
            log_activity(
                request.user,
                'EXPORT',
                'Trading',
                f"Exported Trading Report ({export_section or context['report_type']}) to PDF",
                request,
            )
            return export_trading_report_pdf(context, section=export_section)

        return render(request, self.template_name, context)


class ExportTradingCSVView(LoginRequiredMixin, TradingAccessRequiredMixin, View):
    def get(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="trading_history.csv"'

        writer = csv.writer(response)
        writer.writerow([
            'Date', 'Account', 'Broker', 'Symbol', 'Market Type',
            'Direction', 'Lot Size', 'Entry Price', 'Exit Price',
            'Gross P/L', 'Commission', 'Swap Fee', 'Net P/L', 'Status', 'Strategy'
        ])

        trades = Trade.objects.select_related('account').all().order_by('-trade_date')
        for t in trades:
            writer.writerow([
                str(t.trade_date),
                t.account.name,
                t.account.broker_name,
                t.symbol,
                t.market_type,
                t.direction,
                float(t.lot_size),
                float(t.entry_price),
                float(t.exit_price) if t.exit_price else '',
                float(t.profit_loss),
                float(t.commission),
                float(t.swap_fee),
                float(t.net_profit),
                t.status,
                t.strategy or ''
            ])
        log_activity(request.user, 'EXPORT', 'Trading', 'Exported Trading History to CSV', request)
        return response


class ExportTradingExcelView(LoginRequiredMixin, TradingAccessRequiredMixin, View):
    def get(self, request):
        headers = [
            'Date', 'Account', 'Broker', 'Symbol', 'Market',
            'Buy/Sell', 'Lot Size', 'Entry Price', 'Exit Price',
            'Gross P/L', 'Commission', 'Swap', 'Net P/L ($)', 'Status'
        ]
        rows = []
        trades = Trade.objects.select_related('account').all().order_by('-trade_date')
        for t in trades:
            rows.append([
                str(t.trade_date),
                t.account.name,
                t.account.broker_name,
                t.symbol,
                t.market_type,
                t.direction,
                float(t.lot_size),
                float(t.entry_price),
                float(t.exit_price) if t.exit_price else '-',
                float(t.profit_loss),
                float(t.commission),
                float(t.swap_fee),
                float(t.net_profit),
                t.status
            ])
        log_activity(request.user, 'EXPORT', 'Trading', 'Exported Trading History to Excel', request)
        return render_to_excel('trading_performance.xlsx', 'Trading Performance', headers, rows)


class ExportTradingPDFView(LoginRequiredMixin, TradingAccessRequiredMixin, View):
    def get(self, request):
        headers = ['Date', 'Account', 'Symbol', 'Type', 'Buy/Sell', 'Lots', 'Net P/L ($)', 'Status']
        rows = []
        trades = Trade.objects.select_related('account').all().order_by('-trade_date')[:150]
        for t in trades:
            rows.append([
                str(t.trade_date),
                t.account.name[:15],
                t.symbol,
                t.market_type,
                t.direction,
                f"{t.lot_size:.2f}",
                f"${t.net_profit:,.2f}",
                t.status
            ])
        log_activity(request.user, 'EXPORT', 'Trading', 'Exported Trading Performance Report to PDF', request)
        return render_to_pdf('trading_performance_report.pdf', 'Trading Performance Report', headers, rows)


class TradingInvoiceQRVerifyView(View):
    """Public QR scan verification page for Mian Traders invoices — no login required."""
    def get(self, request, invoice_number):
        from django.http import Http404
        s_inv = TradingSalesInvoice.objects.filter(invoice_number=invoice_number).first()
        p_inv = TradingPurchaseInvoice.objects.filter(invoice_number=invoice_number).first() if not s_inv else None
        invoice = s_inv or p_inv
        if not invoice:
            raise Http404(f"Trading Invoice '{invoice_number}' not found.")

        is_sales = bool(s_inv)
        party_label = 'Billed To Customer / Buyer' if is_sales else 'Supplier / Grower Details'
        party_name = invoice.customer_name if is_sales else invoice.supplier_name
        doc_badge = 'OFFICIAL CROP SALES INVOICE' if is_sales else 'OFFICIAL CROP PURCHASE INVOICE'
        doc_type_title = 'Sales Invoice' if is_sales else 'Purchase Invoice'

        return render(request, 'trading/invoice_qr_verify.html', {
            'invoice': invoice,
            'is_sales': is_sales,
            'party_label': party_label,
            'party_name': party_name,
            'doc_badge': doc_badge,
            'doc_type_title': doc_type_title,
        })

