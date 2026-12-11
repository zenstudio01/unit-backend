from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from unit_app.models import SubscriptionPackage


PACKAGE_TYPE = "project_management"


# =====================================================
# DEFAULT PACKAGE CONFIGURATION
# =====================================================

DEFAULT_CONFIG = {
    "package_type": PACKAGE_TYPE,

    # Property management limits
    "max_properties": 0,
    "max_units": 0,
    "max_portfolios": 0,

    # Property management features
    "has_maintenance": False,
    "has_kaskazi_integration": False,
    "has_owner_portal": False,
    "has_tenant_portal": False,

    # Project management features
    "has_project_planning": False,
    "has_task_management": False,
    "has_milestones": False,
    "has_site_diary": False,
    "has_project_schedules": False,
    "has_boq": False,
    "has_expense_management": False,
    "has_procurement": False,
    "has_workforce_management": False,
    "has_risk_management": False,
    "has_stakeholder_management": False,
    "has_quality_control": False,
    "has_document_management": False,
    "has_project_closeout": False,
    "has_off_plan_sales": False,
    "has_project_reports": False,

    # Shared features
    "has_financial_reports": False,
    "has_advanced_reports": False,
    "has_api_access": False,
    "has_priority_support": False,

    # Configuration
    "is_active": True,
    "is_custom_pricing": False,
    "is_recommended": False,
}


# =====================================================
# STARTER FEATURES
# =====================================================

STARTER_FEATURES = {
    "has_project_planning": True,
    "has_task_management": True,
    "has_milestones": True,
    "has_site_diary": True,
    "has_project_schedules": True,
    "has_project_reports": True,
}


# =====================================================
# GROWTH FEATURES
# =====================================================

GROWTH_FEATURES = {
    **STARTER_FEATURES,

    "has_boq": True,
    "has_expense_management": True,
    "has_procurement": True,
    "has_workforce_management": True,
    "has_risk_management": True,
    "has_stakeholder_management": True,
    "has_financial_reports": True,
}


# =====================================================
# PROFESSIONAL FEATURES
# =====================================================

PROFESSIONAL_FEATURES = {
    **GROWTH_FEATURES,

    "has_quality_control": True,
    "has_document_management": True,
    "has_project_closeout": True,
    "has_off_plan_sales": True,
    "has_advanced_reports": True,
    "has_priority_support": True,
}


# =====================================================
# ENTERPRISE FEATURES
# =====================================================

ENTERPRISE_FEATURES = {
    **PROFESSIONAL_FEATURES,

    "has_api_access": True,
}


# =====================================================
# PROJECT MANAGEMENT PACKAGES
# =====================================================

PROJECT_PACKAGES = [

    # =================================================
    # STARTER
    # =================================================

    {
        **DEFAULT_CONFIG,
        **STARTER_FEATURES,

        "code": "project_starter",
        "name": "Starter",

        "description": (
            "Perfect for individual contractors, small "
            "construction companies and project managers "
            "who need essential tools to plan, organize "
            "and monitor construction projects."
        ),

        "monthly_price": Decimal("1500.00"),
        "yearly_price": Decimal("15000.00"),

        "max_projects": 3,
        "max_users": 5,
        "max_workforce": 20,

        "sort_order": 1,
    },

    # =================================================
    # GROWTH
    # =================================================

    {
        **DEFAULT_CONFIG,
        **GROWTH_FEATURES,

        "code": "project_growth",
        "name": "Growth",

        "description": (
            "Designed for growing construction companies "
            "that need advanced project planning, workforce "
            "management, procurement, expense tracking "
            "and financial control."
        ),

        "monthly_price": Decimal("3500.00"),
        "yearly_price": Decimal("35000.00"),

        "max_projects": 10,
        "max_users": 15,
        "max_workforce": 100,

        "is_recommended": True,

        "sort_order": 2,
    },

    # =================================================
    # PROFESSIONAL
    # =================================================

    {
        **DEFAULT_CONFIG,
        **PROFESSIONAL_FEATURES,

        "code": "project_professional",
        "name": "Professional",

        "description": (
            "A comprehensive construction management "
            "solution for established contractors, "
            "developers and construction companies "
            "managing multiple complex projects."
        ),

        "monthly_price": Decimal("7500.00"),
        "yearly_price": Decimal("75000.00"),

        "max_projects": 30,
        "max_users": 50,
        "max_workforce": 500,

        "sort_order": 3,
    },

    # =================================================
    # ENTERPRISE
    # =================================================

    {
        **DEFAULT_CONFIG,
        **ENTERPRISE_FEATURES,

        "code": "project_enterprise",
        "name": "Enterprise",

        "description": (
            "A scalable construction management solution "
            "for large construction firms, developers "
            "and organizations requiring unlimited "
            "resources, advanced reporting, API access "
            "and priority technical support."
        ),

        # Custom pricing
        "monthly_price": Decimal("0.00"),
        "yearly_price": Decimal("0.00"),

        # Null means unlimited
        "max_projects": None,
        "max_users": None,
        "max_workforce": None,

        "is_custom_pricing": True,

        "sort_order": 4,
    },
]


# =====================================================
# MANAGEMENT COMMAND
# =====================================================

class Command(BaseCommand):

    help = (
        "Create or update UNIT Project Management "
        "subscription packages."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview changes without saving them.",
        )

        parser.add_argument(
            "--create-only",
            action="store_true",
            help="Create missing packages without updating existing ones.",
        )

    @transaction.atomic
    def handle(self, *args, **options):

        dry_run = options["dry_run"]
        create_only = options["create_only"]

        created_count = 0
        updated_count = 0
        skipped_count = 0

        self.stdout.write("")
        self.stdout.write(
            self.style.MIGRATE_HEADING(
                "UNIT PROJECT MANAGEMENT PACKAGES"
            )
        )
        self.stdout.write("=" * 60)

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: No changes will be saved."
                )
            )

        for package_data in PROJECT_PACKAGES:

            data = package_data.copy()
            code = data.pop("code")

            existing_package = (
                SubscriptionPackage.objects
                .select_for_update()
                .filter(code=code)
                .first()
            )

            # Prevent accidental modification of packages
            # belonging to another subscription category.

            if (
                existing_package
                and existing_package.package_type != PACKAGE_TYPE
            ):
                raise CommandError(
                    f"Package code '{code}' already belongs "
                    f"to another subscription category."
                )

            # Skip existing packages when using --create-only.

            if existing_package and create_only:

                skipped_count += 1

                self.stdout.write(
                    self.style.WARNING(
                        f"SKIPPED: {existing_package.name}"
                    )
                )

                continue

            if existing_package:

                package = existing_package

                for field, value in data.items():
                    setattr(package, field, value)

                package.full_clean()
                package.save()

                updated_count += 1

                self.stdout.write(
                    self.style.WARNING(
                        f"UPDATED: {package.name}"
                    )
                )

            else:

                package = SubscriptionPackage(
                    code=code,
                    **data,
                )

                package.full_clean()
                package.save()

                created_count += 1

                self.stdout.write(
                    self.style.SUCCESS(
                        f"CREATED: {package.name}"
                    )
                )

            self.print_package_details(package)

        # Roll back database changes when previewing.

        if dry_run:
            transaction.set_rollback(True)

        self.stdout.write("")
        self.stdout.write("=" * 60)

        self.stdout.write(
            self.style.MIGRATE_HEADING("SUMMARY")
        )

        self.stdout.write(
            f"Created: {created_count}"
        )

        self.stdout.write(
            f"Updated: {updated_count}"
        )

        self.stdout.write(
            f"Skipped: {skipped_count}"
        )

        self.stdout.write(
            f"Total configured packages: {len(PROJECT_PACKAGES)}"
        )

        self.stdout.write("=" * 60)

        if dry_run:

            self.stdout.write(
                self.style.WARNING(
                    "Dry run completed. "
                    "No database changes were saved."
                )
            )

        else:

            self.stdout.write(
                self.style.SUCCESS(
                    "Project management packages "
                    "seeded successfully."
                )
            )

    # =================================================
    # PRINT PACKAGE DETAILS
    # =================================================

    def print_package_details(self, package):

        def format_limit(value):

            if value is None:
                return "Unlimited"

            return str(value)

        self.stdout.write(
            f"  Code: {package.code}"
        )

        self.stdout.write(
            f"  Category: {package.package_type}"
        )

        if package.is_custom_pricing:

            self.stdout.write(
                "  Pricing: Contact Sales"
            )

        else:

            self.stdout.write(
                f"  Monthly: KES {package.monthly_price:,.2f}"
            )

            self.stdout.write(
                f"  Yearly: KES {package.yearly_price:,.2f}"
            )

        self.stdout.write(
            f"  Projects: {format_limit(package.max_projects)}"
        )

        self.stdout.write(
            f"  Team members: {format_limit(package.max_users)}"
        )

        self.stdout.write(
            f"  Workforce: {format_limit(package.max_workforce)}"
        )

        if package.is_recommended:

            self.stdout.write(
                "  Recommended: Yes"
            )

        self.stdout.write("")