"""
Reset and Clean Database utilities for Nowshera Seed Corporation ERP.
Removes test/dummy data while preserving master structures and admin credentials.
"""
from django.db import transaction

def wipe_transactional_data(stdout=None):
    def log(msg):
        if stdout:
            stdout.write(msg)
        else:
            print(msg)

    with transaction.atomic():
        log("Deleting trading transactions and accounts...")
        from apps.trading.models import (
            TradingSalesItem, TradingSalesInvoice,
            TradingPurchaseItem, TradingPurchaseInvoice,
            TradingGatePass, Trade, Deposit, Withdrawal, TradingAccount
        )
        TradingSalesItem.objects.all().delete()
        TradingSalesInvoice.objects.all().delete()
        TradingPurchaseItem.objects.all().delete()
        TradingPurchaseInvoice.objects.all().delete()
        TradingGatePass.objects.all().delete()
        Trade.objects.all().delete()
        Deposit.objects.all().delete()
        Withdrawal.objects.all().delete()
        TradingAccount.objects.all().delete()

        log("Deleting sales invoices, items, and quotations...")
        from apps.sales.models import SalesItem, SalesInvoice, QuotationItem, Quotation
        SalesItem.objects.all().delete()
        SalesInvoice.objects.all().delete()
        QuotationItem.objects.all().delete()
        Quotation.objects.all().delete()

        log("Deleting purchase invoices and items...")
        from apps.purchases.models import PurchaseItem, PurchaseInvoice
        PurchaseItem.objects.all().delete()
        PurchaseInvoice.objects.all().delete()

        log("Deleting gate passes...")
        from apps.gatepass.models import GatePass
        GatePass.objects.all().delete()

        log("Deleting inventory movements, adjustments, and processing...")
        from apps.inventory.models import StockMovement, StockAdjustment, SeedProcessing
        StockMovement.objects.all().delete()
        StockAdjustment.objects.all().delete()
        SeedProcessing.objects.all().delete()

        log("Deleting wastage invoices and stock movements...")
        from apps.wastage.models import (
            WastageInvoiceItem, WastageInvoice,
            WastageMovement, WastageStock, WastageRateHistory
        )
        WastageInvoiceItem.objects.all().delete()
        WastageInvoice.objects.all().delete()
        WastageMovement.objects.all().delete()
        WastageStock.objects.all().delete()
        WastageRateHistory.objects.all().delete()

        log("Deleting journal vouchers and expense records...")
        from apps.finance.models import JournalItem, JournalVoucher
        JournalItem.objects.all().delete()
        JournalVoucher.objects.all().delete()

        from apps.expenses.models import Expense
        Expense.objects.all().delete()

        log("Deleting voice sessions, feedback, and website inquiries...")
        try:
            from apps.voice.models import VoiceDraftSession
            VoiceDraftSession.objects.all().delete()
        except Exception:
            pass

        from apps.dashboard.models import WebsiteFeedback, WebsiteInquiry
        WebsiteFeedback.objects.all().delete()
        WebsiteInquiry.objects.all().delete()

        log("Deleting seed batches, dummy seeds, and brands...")
        from apps.seeds.models import SeedBatch, Seed, Brand
        SeedBatch.objects.all().delete()
        Seed.objects.all().delete()
        Brand.objects.all().delete()

        log("Deleting customers and suppliers...")
        from apps.customers.models import Customer
        from apps.suppliers.models import Supplier
        Customer.objects.all().delete()
        Supplier.objects.all().delete()

        log("Deleting demo audit logs and sessions...")
        from apps.accounts.models import AuditLog, User
        AuditLog.objects.all().delete()

        try:
            from django.contrib.sessions.models import Session
            Session.objects.all().delete()
        except Exception:
            pass

        try:
            from django.contrib.admin.models import LogEntry
            LogEntry.objects.all().delete()
        except Exception:
            pass

        # Remove non-admin / demo users
        User.objects.filter(is_superuser=False).delete()
        log("Wiped all transactional and test data successfully.")


def seed_master_structures(stdout=None):
    def log(msg):
        if stdout:
            stdout.write(msg)
        else:
            print(msg)

    from apps.accounts.models import Role, User
    from apps.settings_app.models import CompanyProfile
    from apps.seeds.models import CropType, SeedCategory
    from apps.finance.models import AccountCategory, ChartOfAccount
    from apps.expenses.models import ExpenseCategory
    from apps.wastage.models import WastageType

    # 1. System Roles
    roles_data = [
        ('ADMIN', 'Full system administrative control'),
        ('MANAGER', 'Operational management and approvals'),
        ('OPERATOR', 'Data entry and daily operations'),
        ('ACCOUNTANT', 'Financial accounts, vouchers, and reporting'),
        ('STORE_KEEPER', 'Stock, warehouse, and gate pass management'),
        ('SALESMAN', 'POS sales terminal and customer invoices'),
    ]
    for r_name, r_desc in roles_data:
        Role.objects.get_or_create(name=r_name, defaults={'description': r_desc})
    admin_role = Role.objects.get(name='ADMIN')

    # 2. Superuser Admin
    admin_user, _ = User.objects.get_or_create(
        username='admin',
        defaults={
            'email': 'admin@seederp.com',
            'first_name': 'Super',
            'last_name': 'Admin',
            'is_staff': True,
            'is_superuser': True,
            'role': admin_role,
        }
    )
    admin_user.set_password('admin123')
    admin_user.is_staff = True
    admin_user.is_superuser = True
    admin_user.is_active = True
    admin_user.role = admin_role
    admin_user.save()

    # 3. Company Profile
    company = CompanyProfile.get_instance()
    company.name = 'NOWSHERA SEED CORPORATION'
    company.phone = '+92 303 9796032'
    company.mobile = '+92 303 9796032'
    company.email = 'chnaeemakram17@gmail.com'
    company.address = 'Sani Pull, Rahim Yar Khan, Punjab, Pakistan'
    company.city = 'Rahim Yar Khan'
    company.erp_base_url = 'https://nowsheraseed.onrender.com'
    company.save()

    # 4. Crop Types
    crops = [
        ('Wheat', 'Grain crop varieties'),
        ('Rice', 'Aromatic & Coarse Rice varieties'),
        ('Cotton', 'Bt Cotton hybrids'),
        ('Maize', 'Hybrid Corn & Maize'),
        ('Barley', 'Hordeum vulgare'),
        ('Peddy', 'Hybrid Seeds'),
    ]
    for name, desc in crops:
        CropType.objects.get_or_create(name=name, defaults={'description': desc})

    # 5. Seed Categories
    categories = [
        ('Certified Seed', 'Certified seed quality tag'),
        ('Foundation Seed', 'Foundation seed grade'),
        ('Approved Seed', 'Officially approved seed grade'),
    ]
    for name, desc in categories:
        SeedCategory.objects.get_or_create(name=name, defaults={'description': desc})

    # 6. Finance Categories & Chart of Accounts
    account_cats = {
        'ASSET': ('Assets', [
            ('1000', 'Cash in Hand'),
            ('1010', 'Bank Account (Meezan/HBL)'),
            ('1100', 'Accounts Receivable (Customers)'),
            ('1200', 'Inventory Asset (Seed Stock)'),
        ]),
        'LIABILITY': ('Liabilities', [
            ('2000', 'Accounts Payable (Suppliers)'),
            ('2100', 'Sales Tax Payable (GST)'),
        ]),
        'EQUITY': ('Equity', [
            ('3000', 'Owner Capital Account'),
        ]),
        'REVENUE': ('Revenue', [
            ('4000', 'Seed Sales Revenue'),
            ('4100', 'Wholesale Revenue'),
        ]),
        'EXPENSE': ('Expenses', [
            ('5000', 'Cost of Goods Sold (COGS)'),
            ('6000', 'Office Expenses'),
            ('6010', 'Salaries & Wages'),
            ('6020', 'Electricity & Utilities'),
            ('6030', 'Fuel & Transport'),
            ('6040', 'Building Rent'),
            ('6050', 'Repair & Maintenance'),
        ]),
    }

    for cat_code, (cat_desc, accounts) in account_cats.items():
        cat_obj, _ = AccountCategory.objects.get_or_create(
            name=cat_code,
            defaults={'description': cat_desc}
        )
        for code, acc_name in accounts:
            ChartOfAccount.objects.get_or_create(
                code=code,
                defaults={'name': acc_name, 'category': cat_obj, 'is_active': True}
            )

    # 7. Expense Categories
    exp_cats = [
        ('Utility Bills', 'Electricity, Water, Gas and Internet bills'),
        ('Office & Warehouse Rent', 'Building and storage facility rent'),
        ('Staff Salaries & Wages', 'Employee salaries, overtime, and daily labor wages'),
        ('Transport & Freight', 'Logistics, cargo, and delivery expenses'),
        ('Fuel & Vehicle Maintenance', 'Diesel, petrol, oil, and vehicle repairs'),
        ('Office Supplies & Stationery', 'Paper, printing, pens, and office consumables'),
        ('Seed Testing & Certification', 'FSC&RD lab fees, quality testing, and tags'),
        ('Packaging & Bagging Supplies', 'Bags, thread, stencils, and packaging materials'),
        ('Repair & Maintenance', 'Machinery, generator, and facility maintenance'),
        ('Meals & Refreshments', 'Staff tea, meals, and entertainment'),
        ('Miscellaneous Expenses', 'Other operational and administrative expenses'),
        ('Bar Dana', 'PP Bags'),
    ]
    for name, desc in exp_cats:
        ExpenseCategory.objects.get_or_create(name=name, defaults={'description': desc})

    # 8. Wastage Types
    wastage_types = [
        ('Broken Seed', 'Broken, damaged, or split seeds separated during grading', 35.00),
        ('Husk & Chaff', 'Husk, chaff, straw, and light organic debris separated during aspiration', 12.00),
        ('Low-Grade Screenings', 'Undersized seeds and fine particles screened out during cleaning', 25.00),
    ]
    for w_name, w_desc, w_price in wastage_types:
        WastageType.objects.get_or_create(
            name=w_name,
            defaults={'description': w_desc, 'price_per_kg': w_price}
        )

    log("Master configuration & admin user verified.")
