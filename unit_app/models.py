from django.contrib.auth.models import AbstractUser,  BaseUserManager
from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid

from decimal import Decimal

from django.conf import settings


from decimal import Decimal
from django.db import models
from django.db.models import Q
from math import ceil


from django.core.exceptions import ValidationError

from django.core.validators import FileExtensionValidator

from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)


# user model
class UserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError("Username is required")
        if not email:
            raise ValueError("Email is required")

        email = self.normalize_email(email)

        user = self.model(
            username=username,
            email=email,
            **extra_fields
        )

        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractUser):
    STATUS_CHOICES = (
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("pending", "Pending"),
        ("suspended", "Suspended"),
        ("deactivated", "Deactivated"),
    )
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(max_length=150, unique=True, default="johndoe@example.com")
    phone_number = models.CharField(max_length=20, unique=True)
    username = models.CharField(max_length=150, unique=True)
    profile_image = models.URLField(default="https://res.cloudinary.com/dc68huvjj/image/upload/v1748102584/kwwwa0avlfoeybpi3key.png")
    phone_verified = models.BooleanField(default=False)
    email_verified = models.BooleanField(default=False)
    role = models.CharField(max_length=100, default="user")
    requested_role = models.CharField(max_length=100, default="")
    email_verification_token = models.CharField(max_length=255, null=True, blank=True)
    reset_token = models.CharField(max_length=255, null=True, blank=True)
    expo_token = models.CharField(max_length=100, default="")
    is_verified = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['email']

    objects = UserManager()

    def __str__(self):
        return self.username


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    national_id_number = models.CharField(max_length=50, blank=True, null=True)
    kra_pin = models.CharField(max_length=50, blank=True, null=True)
    gender = models.CharField(max_length=10, blank=True, null=True)
    date_of_birth = models.DateField(blank=True, null=True)
    county = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s Profile"


class UserSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sessions')
    refresh_token_id = models.CharField(max_length=255, unique=True)
    device_name = models.CharField(max_length=255, blank=True, null=True)
    device_type = models.CharField(max_length=255, blank=True, null=True)
    operating_system = models.CharField(max_length=255, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    last_used_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    def __str__(self):
        return f"{self.user.username} - {self.refresh_token_id}"


class OTPVerification(models.Model):
    PURPOSE_CHOICES = (
        ("registration", "Registration"),
        ("password_reset", "Password Reset"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="otp_verifications",
    )

    code = models.CharField(
        max_length=6,
    )

    purpose = models.CharField(
        max_length=30,
        choices=PURPOSE_CHOICES,
    )

    expires_at = models.DateTimeField()

    is_used = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )


class Organization(models.Model):
    ORGANIZATION_TYPES = [
        ('property_manager', 'Property Manager'),
        ('landlord', 'Landlord'),
        ('developer', 'Developer'),
        ('contractor', 'Contractor'),
        ('consultancy', 'Consultancy'),
        ('investor', 'Investor'),
        ('corporate_client', 'Corporate Client'),
        ('other', 'Other'),
    ]
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='organizations')
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    organization_type = models.CharField(max_length=100, blank=True, null=True)
    kra_pin = models.CharField(max_length=50, blank=True, null=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    logo = models.URLField(default="https://res.cloudinary.com/dc68huvjj/image/upload/v1748102584/kwwwa0avlfoeybpi3key.png")
    country = models.CharField(max_length=100, blank=True, null=True)
    county = models.CharField(max_length=100, blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    website = models.URLField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def get_subscription(
        self,
        package_type="property_management",
    ):
        return self.subscriptions.select_related(
            "package"
        ).filter(
            package_type=package_type,
        ).first()


    @property
    def property_subscription(self):
        return self.get_subscription(
            "property_management"
        )


    @property
    def project_subscription(self):
        return self.get_subscription(
            "project_management"
        )


    @property
    def has_active_property_subscription(self):
        subscription = self.property_subscription

        return bool(
            subscription
            and subscription.is_active_subscription
        )


    @property
    def has_active_project_subscription(self):
        subscription = self.project_subscription

        return bool(
            subscription
            and subscription.is_active_subscription
        )

    def __str__(self):
        return self.name


class OrganizationBranch(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=255)
    branch_code = models.CharField(max_length=100, unique=True)
    email = models.EmailField(max_length=255, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    county = models.CharField(max_length=100, blank=True, null=True)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.organization.name}"


class Role(models.Model):
    ROLES_NAMES = [
        ("organization_owner", "Organization Owner"),
        ("organization_admin", "Organization Admin"),
        ("property_manager", "Property Manager"),

        # PROJECT MANAGEMENT
        ("project_manager", "Project Manager"),
        ("site_manager", "Site Manager"),
        ("site_engineer", "Site Engineer"),
        ("quantity_surveyor", "Quantity Surveyor"),
        ("project_accountant", "Project Accountant"),

        ("accountant", "Accountant"),
        ("landlord", "Landlord"),
        ("tenant", "Tenant"),
        ("investor", "Investor"),
        ("caretaker", "Caretaker"),
        ("leasing_agent", "Leasing Agent"),
        ("support_agent", "Support Agent"),
    ]
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='roles')
    code = models.CharField(max_length=50)
    name = models.CharField(max_length=100, choices=ROLES_NAMES)
    description = models.TextField(blank=True, null=True)
    scope = models.CharField(max_length=100, blank=True, null=True)
    is_system_role = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Permission(models.Model):
    MODULES = [
        # 
        ("property", "Property"),
        ("lease", "Lease"),
        ("rent", "Rent"),
        ("maintenance", "Maintenance"),

        # PROJECT MANAGEMENT
        ("project", "Project"),
        ("project_phase", "Project Phase"),
        ("project_task", "Project Task"),
        ("project_milestone", "Project Milestone"),
        ("site_diary", "Site Diary"),
        ("boq", "Bill of Quantities"),
        ("contractor", "Contractor"),
        ("project_risk", "Project Risk"),
        ("project_report", "Project Report"),
    ]
    ACTIONS = [
        ('create', 'Create'),
        ('read', 'Read'),
        ('update', 'Update'),
        ('delete', 'Delete'),
        ('approve', 'Approve'),
        ('assign', 'Assign'),
        ('record_payment', 'Record Payment'),
    ]
    module = models.CharField(max_length=100, choices=MODULES)
    action = models.CharField(max_length=100, choices=ACTIONS)
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='role_permissions')
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE, related_name='permission_roles')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.role.name} - {self.permission.name}"



class OrganizationMembership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='organization_memberships')
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='memberships')
    roles = models.ManyToManyField(Role, related_name='memberships')
    primary_role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True, related_name="primary_memberships")
    employee_number = models.CharField(max_length=50, unique=True)
    job_title = models.CharField(max_length=100, blank=True, null=True)
    is_primary_contact = models.BooleanField(default=False)
    invited_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='invited_memberships')
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.organization.name} - {self.roles.all().first().name}"



class OrganizationInvitation(models.Model):
    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
    )

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="invitations",
    )

    first_name = models.CharField(
        max_length=100
    )

    middle_name = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    last_name = models.CharField(
        max_length=100
    )

    email = models.EmailField()

    phone_number = models.CharField(
        max_length=20,
        blank=True,
        default="",
    )

    roles = models.ManyToManyField(
        Role,
        related_name="invitations",
    )

    primary_role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="primary_invitations",
    )

    invited_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_invitations",
    )

    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    expires_at = models.DateTimeField()

    accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return (
            f"{self.email} - "
            f"{self.organization.name}"
        )

class Portifolio(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='portifolios')
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='managed_portifolios')
    status = models.CharField(max_length=20, choices=(("active", "Active"), ("inactive", "Inactive")), default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.organization.name}"


class Property(models.Model):
    PROPERTY_TYPES = [
        ('apartment', 'Apartment'),
        ('house', 'House'),
        ('office', 'Office'),
        ('mall', 'Mall'),
        ('warehouse', 'Warehouse'),
        ('hostel', 'Hostel'),
        ('residential', 'Residential'),
        ('retail', 'Retail'),
        ('warehouse', 'Warehouse'),
        ('industrial', 'Industrial'),
        ('land', 'Land'),
        ('mixed_use', 'Mixed Use'),
        ('student_housing', 'Student Housing'),
        ('other', 'Other'),
    ]
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='properties')
    portifolio = models.ForeignKey(Portifolio, on_delete=models.CASCADE, related_name='properties')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_properties')
    property_code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    property_type = models.CharField(max_length=100, choices=PROPERTY_TYPES)
    ownership_type = models.CharField(max_length=100)
    code = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    county = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20, blank=True, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, blank=True, null=True)
    year_built = models.PositiveIntegerField(blank=True, null=True)
    total_land_area = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    status = models.CharField(max_length=20, choices=(("active", "Active"), ("inactive", "Inactive")), default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.portifolio.name}"


class PropertyImage(models.Model):
    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="images",
    )

    image_url = models.URLField()

    public_id = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    is_cover = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"{self.property.name} - Image"


class Building(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='buildings')
    name = models.CharField(max_length=255)
    building_code = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    year_built = models.PositiveIntegerField(blank=True, null=True)
    number_of_floors = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=(("active", "Active"), ("inactive", "Inactive")), default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.property.name}"


class Floor(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='floors')
    name = models.CharField(max_length=255)
    floor_code = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)
    floor_number = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=(("active", "Active"), ("inactive", "Inactive")), default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.building.name}"


class Unit(models.Model):
    STATUS_CHOICES = [
        ('available', 'Available'),
        ('occupied', 'Occupied'),
        ('under_maintenance', 'Under Maintenance'),
    ]
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='units')
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='units')
    floor = models.ForeignKey(Floor, on_delete=models.CASCADE, related_name='units')
    name = models.CharField(max_length=255)
    unit_code = models.CharField(max_length=100, unique=True)
    unit_type = models.CharField(max_length=100)
    bedrooms = models.PositiveIntegerField()
    bathrooms = models.PositiveIntegerField()
    square_footage = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2)
    deposit_amount = models.DecimalField(max_digits=10, decimal_places=2)
    service_charge = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="available")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.floor.name}"



class Amenity(models.Model):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="amenities",
        null=True,
        blank=True,
    )

    name = models.CharField(
        max_length=100
    )

    description = models.TextField(
        blank=True,
        null=True
    )

    amenity_type = models.CharField(
        max_length=100
    )

    is_system = models.BooleanField(
        default=False
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "name",
                ],
                name=
                    "unique_organization_amenity",
            )
        ]

    def __str__(self):
        return self.name


class PropertyAmenity(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='property_amenity')
    amenity = models.ForeignKey(Amenity, on_delete=models.CASCADE, related_name='prop_amenity')
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.amenity.name



class PropertyExpense(models.Model):
    CATEGORY_CHOICES = [
        ('repairs','Repairs & Maintenance'), ('utilities','Utilities'),
        ('cleaning','Cleaning'), ('security','Security'), ('insurance','Insurance'),
        ('taxes','Rates & Taxes'), ('management','Management Fees'),
        ('supplies','Supplies'), ('landscaping','Landscaping'),
        ('other','Other'),
    ]
    PAYMENT_METHODS = [('cash','Cash'),('mpesa','M-Pesa'),('bank','Bank Transfer'),('card','Card'),('other','Other')]
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='property_expenses')
    property = models.ForeignKey('Property', on_delete=models.PROTECT, related_name='operating_expenses')
    unit = models.ForeignKey('Unit', on_delete=models.PROTECT, null=True, blank=True, related_name='operating_expenses')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    expense_date = models.DateField()
    vendor = models.CharField(max_length=200, blank=True)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='cash')
    reference = models.CharField(max_length=120, blank=True)
    receipt_url = models.URLField(max_length=1000, blank=True)
    receipt_public_id = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='recorded_property_expenses')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-expense_date', '-id']
        indexes = [models.Index(fields=['organization','expense_date'])]

    def __str__(self):
        return f'{self.property.name}: {self.title} ({self.amount})'



class UnitAmenity(models.Model):
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='unit_amenity')
    amenity = models.ForeignKey(Amenity, on_delete=models.CASCADE, related_name='uni_amenity')
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.amenity.name


class Asset(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='organization_asset')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='property_asset')
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='building_asset')
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='unit_asset')
    asset_code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    purchase_date = models.DateTimeField(auto_now_add=True)
    purchase_price = models.DecimalField(max_digits=10, decimal_places=2)
    current_value = models.DecimalField(max_digits=10, decimal_places=2)
    depreciation_method = models.CharField(max_length=100)
    useful_life_years = models.PositiveIntegerField()
    warranty_expiry = models.DateTimeField()
    condition = models.CharField(max_length=200)
    status = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class AssetDepreciationEntries(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name='asset_depreciation')
    period_start = models.DateTimeField(auto_now_add=True)
    period_end = models.DateTimeField()
    opening_value = models.DecimalField(max_digits=10, decimal_places=2)
    depreciation_amount = models.DecimalField(max_digits=10, decimal_places=2)
    closing_value = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)


    def __str__(self):
        return self.asset.name


class Inspection(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='organization_inspections')
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='property_inspections')
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='building_inspections')
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='unit_inspections')
    inspector = models.ForeignKey(User, on_delete=models.CASCADE, related_name='unit_inspector')
    inspection_type = models.CharField(max_length=100)
    scheduled_date = models.DateTimeField()
    completed_at = models.DateTimeField()
    status = models.CharField(max_length=100)
    summary = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.inspection_type

class InspectionItem(models.Model):
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name='inspection')
    area = models.CharField(max_length=100)
    item = models.CharField(max_length=100)
    condition = models.CharField(max_length=100)
    notes = models.TextField(blank=True, null=True)
    requires_action = models.BooleanField(default=False)

    def __str__(self):
        return self.item


class InspectionMedia(models.Model):
    inspection_item = models.ForeignKey(InspectionItem, on_delete=models.CASCADE, related_name='inspection_item')
    file_url = models.URLField()
    file_type = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Item: {self.inspection_item.item}"


# owners and property ownership
class Owner(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='organization')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='user')
    owner_type = models.CharField(max_length=100)
    name = models.CharField(max_length=100)
    email = models.EmailField()
    phone_number = models.CharField(max_length=15)
    national_id_number = models.CharField(max_length=8)
    registration_number = models.CharField(max_length=200)
    kra_pin = models.CharField(max_length=50)
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Owner: {self.user.first_name}, Email: {self.email}"


class PropertyOwnership(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name='owner_property')
    owner = models.ForeignKey(Owner, on_delete=models.CASCADE, related_name='owner_ownership')
    ownership_percentage = models.DecimalField(max_digits=10, decimal_places=2)
    effective_from = models.DateTimeField(auto_now_add=True)
    effective_to = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Property: {property.name}, Owned by: {owner.user.first_name}"

class OwnerBankAccount(models.Model):
    owner = models.ForeignKey(Owner, on_delete=models.CASCADE, related_name='owner_bank_account')
    bank_name = models.CharField(max_length=100)
    account_name = models.CharField(max_length=100)
    account_number = models.CharField(max_length=100) #should be encrypted
    branch_name = models.CharField(max_length=100)
    currency = models.CharField(max_length=10, default="KES")
    is_primary = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Owner: {owner.user.full_name} Bank name: {bank_name}"



# tenants management
class Tenant(models.Model):
    TENANT_TYPES = [
        ("individual", "Individual"),
        ("company", "Company"),
        ("group", "Group"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("blocked", "Blocked"),
    ]
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,related_name="tenants")
    user = models.ForeignKey(User, on_delete=models.SET_NULL,null=True,blank=True,related_name="tenant_profile")
    tenant_type = models.CharField(max_length=20,choices=TENANT_TYPES,default="individual")
    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    phone_number = models.CharField(max_length=20)
    national_id_number = models.CharField(max_length=50,null=True,blank=True)
    kra_pin = models.CharField(max_length=50,null=True,blank=True,)
    occupation = models.CharField(max_length=255, null=True, blank=True)
    employer = models.CharField(max_length=255, null=True,blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return f"{self.full_name} ({self.tenant_type})"


class TenantUnitAssignment(models.Model):
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="tenant_unit_assignments",
    )

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="unit_assignments",
    )

    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="tenant_assignments",
    )

    unit = models.ForeignKey(
        Unit,
        on_delete=models.PROTECT,
        related_name="tenant_assignments",
    )

    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_tenant_assignments",
    )

    move_in_date = models.DateField(
        null=True,
        blank=True,
    )

    notes = models.TextField(
        blank=True,
        default="",
    )

    is_active = models.BooleanField(
        default=True,
    )

    assigned_at = models.DateTimeField(
        auto_now_add=True,
    )

    ended_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["unit"],
                condition=models.Q(
                    is_active=True
                ),
                name=
                    "unique_active_tenant_unit",
            ),
        ]

    def __str__(self):
        return (
            f"{self.tenant.full_name} - "
            f"{self.unit.unit_code}"
        )




class TenantEmergencyContact(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE,related_name="emergency_contacts",)
    name = models.CharField(max_length=255)
    relationship = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20)
    email = models.EmailField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.name} - {self.relationship} ({self.tenant.full_name})"




class TenantScreening(models.Model):
    SCREENING_TYPES = [
        ("identity", "Identity Verification"),
        ("credit", "Credit Check"),
        ("criminal", "Criminal Background Check"),
        ("employment", "Employment Verification"),
        ("income", "Income Verification"),
        ("reference", "Reference Check"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
    ]

    RESULT_CHOICES = [
        ("pending", "Pending"),
        ("passed", "Passed"),
        ("failed", "Failed"),
        ("review_required", "Review Required"),
    ]

    tenant = models.ForeignKey(Tenant,on_delete=models.CASCADE, related_name="screenings")
    screening_type = models.CharField(max_length=30, choices=SCREENING_TYPES)
    provider = models.CharField(max_length=255,null=True,blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES,default="pending",)
    result = models.CharField(max_length=20,choices=RESULT_CHOICES,default="pending")
    notes = models.TextField(blank=True,default="")
    requested_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL,null=True,blank=True,related_name="reviewed_tenant_screenings")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.tenant.full_name} - {self.get_screening_type_display()}"



# lease management - models
class Lease(models.Model):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending_approval", "Pending Approval"),
        ("pending_signature", "Pending Signature"),
        ("active", "Active"),
        ("expired", "Expired"),
        ("terminated", "Terminated"),
        ("cancelled", "Cancelled"),
    ]

    PAYMENT_FREQUENCY_CHOICES = [
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
        ("quarterly", "Quarterly"),
        ("semi_annually", "Semi Annually"),
        ("annually", "Annually"),
    ]

    organization = models.ForeignKey(Organization,on_delete=models.CASCADE,related_name="leases")
    unit = models.ForeignKey("Unit",on_delete=models.PROTECT,related_name="leases")
    lease_number = models.CharField(max_length=100,unique=True)
    start_date = models.DateField()
    end_date = models.DateField()
    monthly_rent = models.DecimalField(max_digits=12,decimal_places=2)
    deposit_amount = models.DecimalField(max_digits=12,decimal_places=2,default=0)
    billing_day = models.PositiveSmallIntegerField(help_text="Day of the month rent is billed (1-31).",)
    payment_frequency = models.CharField(max_length=20,choices=PAYMENT_FREQUENCY_CHOICES,default="monthly")
    grace_period_days = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="draft")

    # =====================================================
    # LEASE DOCUMENT
    # =====================================================

    lease_document_public_id = models.CharField(
        max_length=500,
        null=True,
        blank=True,
    )

    lease_document_filename = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )
    
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="created_leases")
    approved_by = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,blank=True,related_name="approved_leases")
    signed_at = models.DateTimeField(null=True,blank=True,)
    terminated_at = models.DateTimeField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.lease_number} - {self.unit}"





class LeaseTenant(models.Model):
    TENANT_ROLE_CHOICES = [
        ("primary", "Primary Tenant"),
        ("co_tenant", "Co-Tenant"),
        ("occupant", "Occupant"),
        ("guarantor", "Guarantor"),
    ]

    lease = models.ForeignKey(Lease,on_delete=models.CASCADE, related_name="lease_tenants")
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tenant_leases")
    tenant_role = models.CharField(max_length=20, choices=TENANT_ROLE_CHOICES,default="co_tenant")
    is_primary = models.BooleanField(default=False)
    joined_at = models.DateField()
    left_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return f"{self.tenant.full_name} - {self.lease.lease_number}"





class LeaseCharge(models.Model):
    CHARGE_TYPES = [
        ("rent", "Rent"),
        ("service_charge", "Service Charge"),
        ("parking", "Parking"),
        ("water", "Water"),
        ("electricity", "Electricity"),
        ("gas", "Gas"),
        ("security", "Security"),
        ("waste_collection", "Waste Collection"),
        ("internet", "Internet"),
        ("cleaning", "Cleaning"),
        ("other", "Other"),
    ]

    FREQUENCY_CHOICES = [
        ("one_time", "One Time"),
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
        ("quarterly", "Quarterly"),
        ("semi_annually", "Semi Annually"),
        ("annually", "Annually"),
    ]

    lease = models.ForeignKey("Lease", on_delete=models.CASCADE, related_name="charges")
    charge_type = models.CharField(max_length=30,choices=CHARGE_TYPES)
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    frequency = models.CharField(max_length=20,choices=FREQUENCY_CHOICES,default="monthly")
    is_taxable = models.BooleanField(default=False,)
    start_date = models.DateField()
    end_date = models.DateField(null=True,blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.lease.lease_number}"





class LeaseDeposit(models.Model):
    DEPOSIT_TYPES = [
        ("security", "Security Deposit"),
        ("utility", "Utility Deposit"),
        ("key", "Key Deposit"),
        ("cleaning", "Cleaning Deposit"),
        ("damage", "Damage Deposit"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("partially_paid", "Partially Paid"),
        ("paid", "Paid"),
        ("partially_refunded", "Partially Refunded"),
        ("refunded", "Refunded"),
        ("forfeited", "Forfeited"),
    ]

    lease = models.ForeignKey(Lease,on_delete=models.CASCADE,related_name="deposits")
    deposit_type = models.CharField(max_length=30,choices=DEPOSIT_TYPES,default="security")
    required_amount = models.DecimalField(max_digits=12,decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2,default=0)
    status = models.CharField(max_length=25,choices=STATUS_CHOICES,default="pending")
    received_at = models.DateTimeField(null=True,blank=True)
    refunded_at = models.DateTimeField(null=True,blank=True)
    deducted_amount = models.DecimalField(max_digits=12, decimal_places=2,default=0)
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.lease.lease_number}"





class LeaseRenewal(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]

    lease = models.ForeignKey(Lease,on_delete=models.CASCADE,related_name="renewals")
    proposed_start_date = models.DateField()
    proposed_end_date = models.DateField()
    proposed_rent = models.DecimalField(max_digits=12,decimal_places=2)
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default="pending")
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT,related_name="requested_lease_renewals")
    approved_by = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,blank=True,related_name="approved_lease_renewals")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return (f"{self.lease.lease_number} "f"({self.proposed_start_date} - {self.proposed_end_date})")





class LeaseTermination(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
        ("completed", "Completed"),
    ]

    lease = models.ForeignKey(Lease,on_delete=models.CASCADE,related_name="terminations")
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT,related_name="requested_lease_terminations")
    reason = models.TextField()
    notice_date = models.DateField()
    termination_date = models.DateField()
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default="pending")
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,related_name="approved_lease_terminations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return (
            f"{self.lease.lease_number} - "
            f"{self.termination_date} ({self.status})"
        )






class MoveRecord(models.Model):
    MOVE_TYPE_CHOICES = [
        ("move_in", "Move In"),
        ("move_out", "Move Out"),
        ("transfer_in", "Transfer In"),
        ("transfer_out", "Transfer Out"),
    ]

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE,related_name="move_records")
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT,related_name="move_records")
    move_type = models.CharField(max_length=20, choices=MOVE_TYPE_CHOICES)
    scheduled_date = models.DateField()
    completed_date = models.DateField(null=True,blank=True)
    inspection = models.ForeignKey(Inspection, on_delete=models.SET_NULL,null=True,blank=True,related_name="move_records")
    meter_readings = models.JSONField(default=dict, blank=True,help_text="Stores electricity, water, gas, and other meter readings.")
    keys_issued_or_returned = models.JSONField(default=dict,blank=True,help_text="Stores issued or returned keys, access cards, and remotes.")
    notes = models.TextField(blank=True,default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="scheduled")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return (f"{self.lease.lease_number} - {self.unit}")


# rent invoice and payment
class Invoice(models.Model):
    INVOICE_TYPES = [
        ("rent", "Rent"),
        ("deposit", "Deposit"),
        ("utility", "Utility"),
        ("service_charge", "Service Charge"),
        ("parking", "Parking"),
        ("maintenance", "Maintenance"),
        ("penalty", "Penalty"),
        ("refund", "Refund"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("issued", "Issued"),
        ("partially_paid", "Partially Paid"),
        ("paid", "Paid"),
        ("overdue", "Overdue"),
        ("cancelled", "Cancelled"),
        ("void", "Void"),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE,related_name="invoices")
    lease = models.ForeignKey(Lease, on_delete=models.SET_NULL, null=True,blank=True,related_name="invoices")
    tenant = models.ForeignKey(Tenant,on_delete=models.SET_NULL, null=True,blank=True,related_name="invoices")
    property = models.ForeignKey(Property,on_delete=models.SET_NULL,null=True,blank=True,related_name="invoices")
    invoice_number = models.CharField(max_length=100,unique=True)
    invoice_type = models.CharField(max_length=30,choices=INVOICE_TYPES,default="rent")
    issue_date = models.DateField()
    due_date = models.DateField()
    subtotal = models.DecimalField(max_digits=12,decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12,decimal_places=2,default=0)
    discount_amount = models.DecimalField(max_digits=12,decimal_places=2,default=0)
    total_amount = models.DecimalField(max_digits=12,decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12,decimal_places=2,default=0)
    balance = models.DecimalField(max_digits=12,decimal_places=2)
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default="draft")
    created_at = models.DateTimeField(auto_now_add=True,)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return f"{self.invoice_number} - {self.total_amount}"




class InvoiceItem(models.Model):
    CHARGE_TYPES = [
        ("rent", "Rent"),
        ("service_charge", "Service Charge"),
        ("parking", "Parking"),
        ("water", "Water"),
        ("electricity", "Electricity"),
        ("gas", "Gas"),
        ("security", "Security"),
        ("waste_collection", "Waste Collection"),
        ("maintenance", "Maintenance"),
        ("deposit", "Deposit"),
        ("penalty", "Penalty"),
        ("discount", "Discount"),
        ("other", "Other"),
    ]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE,related_name="items")
    charge_type = models.CharField(max_length=30,choices=CHARGE_TYPES, default="other")
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10,decimal_places=2,default=1,)
    unit_price = models.DecimalField(max_digits=12,decimal_places=2)
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2,default=0,help_text="Tax percentage (e.g. 16.00 for 16% VAT).")
    line_total = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.invoice.invoice_number} - {self.description}"







class Payment(models.Model):
    PROVIDER_CHOICES = [
        ("mpesa", "M-Pesa"),
        ("paystack", "Paystack"),
        ("stripe", "Stripe"),
        ("bank", "Bank"),
        ("cash", "Cash"),
        ("other", "Other"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("mobile_money", "Mobile Money"),
        ("card", "Card"),
        ("bank_transfer", "Bank Transfer"),
        ("cash", "Cash"),
        ("cheque", "Cheque"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
        ("refunded", "Refunded"),
        ("partially_refunded", "Partially Refunded"),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="payments")
    tenant = models.ForeignKey(Tenant,on_delete=models.SET_NULL,null=True,blank=True,related_name="payments")
    payment_reference = models.CharField(max_length=100,unique=True,db_index=True)
    external_reference = models.CharField(max_length=255,null=True,blank=True,db_index=True,help_text="Reference returned by the external payment provider.",)
    provider = models.CharField(max_length=30,choices=PROVIDER_CHOICES)
    payment_method = models.CharField(max_length=30,choices=PAYMENT_METHOD_CHOICES)
    amount = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3,default="KES",help_text="ISO 4217 currency code, such as KES, USD, or EUR.")
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="pending",db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,related_name="received_payments")
    metadata = models.JSONField(default=dict,blank=True,help_text="Additional payment provider data.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return (
            f"{self.payment_reference} - "
            f"{self.currency} {self.amount} ({self.status})"
        )





class PaymentAllocation(models.Model):
    payment = models.ForeignKey("Payment",on_delete=models.CASCADE,related_name="allocations")
    invoice = models.ForeignKey("Invoice", on_delete=models.CASCADE,related_name="payment_allocations")
    allocated_amount = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(0.01)])
    allocated_at = models.DateTimeField(auto_now_add=True)


    def __str__(self):
        return (
            f"{self.payment.payment_reference} → "
            f"{self.invoice.invoice_number}: "
            f"{self.allocated_amount}"
        )



class Receipt(models.Model):
    organization = models.ForeignKey(Organization,on_delete=models.CASCADE,related_name="receipts")
    payment = models.ForeignKey(Payment,on_delete=models.CASCADE,related_name="receipts")
    receipt_number = models.CharField(max_length=100, unique=True,db_index=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    issued_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="issued_receipts")
    file_url = models.URLField(max_length=500,null=True,blank=True,help_text="URL to the generated receipt PDF or file.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.receipt_number} - {self.payment.payment_reference}"





class Penalty(models.Model):
    PENALTY_TYPE_CHOICES = [
        ("late_payment", "Late Payment"),
        ("lease_violation", "Lease Violation"),
        ("returned_cheque", "Returned Cheque"),
        ("property_damage", "Property Damage"),
        ("utility", "Utility Penalty"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("applied", "Applied"),
        ("waived", "Waived"),
        ("paid", "Paid"),
        ("cancelled", "Cancelled"),
    ]

    invoice = models.ForeignKey("Invoice",on_delete=models.CASCADE,related_name="penalties")
    penalty_type = models.CharField(max_length=30,choices=PENALTY_TYPE_CHOICES,)
    rate = models.DecimalField(max_digits=5,decimal_places=2,null=True,blank=True,validators=[MinValueValidator(0)],help_text="Percentage rate used to calculate the penalty, e.g. 5.00 for 5%.")
    amount = models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(0)])
    applied_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES,default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return (
            f"{self.invoice.invoice_number} - "
            f"{self.get_penalty_type_display()} "
            f"({self.amount})"
        )





class PaymentReconciliation(models.Model):
    PROVIDER_CHOICES = [
        ("mpesa", "M-Pesa"),
        ("paystack", "Paystack"),
        ("stripe", "Stripe"),
        ("bank", "Bank"),
        ("cash", "Cash"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("matched", "Matched"),
        ("partially_matched", "Partially Matched"),
        ("mismatch", "Mismatch"),
        ("reviewed", "Reviewed"),
        ("closed", "Closed"),
    ]

    organization = models.ForeignKey("Organization",on_delete=models.CASCADE, related_name="payment_reconciliations")
    provider = models.CharField(max_length=30,choices=PROVIDER_CHOICES)
    statement_reference = models.CharField(max_length=100,unique=True,db_index=True)
    period_start = models.DateField()
    period_end = models.DateField()
    expected_amount = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(0)])
    received_amount = models.DecimalField(max_digits=14,decimal_places=2,validators=[MinValueValidator(0)])
    difference = models.DecimalField(max_digits=14,decimal_places=2,default=0,help_text="received_amount - expected_amount")
    status = models.CharField(max_length=30,choices=STATUS_CHOICES,default="pending")
    reviewed_by = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,blank=True,related_name="reviewed_payment_reconciliations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return (
            f"{self.statement_reference} - "
            f"{self.provider} ({self.status})"
        )


# maintenance management
class MaintenanceTicket(models.Model):
    CATEGORY_CHOICES = [
        ("plumbing", "Plumbing"),
        ("electrical", "Electrical"),
        ("carpentry", "Carpentry"),
        ("painting", "Painting"),
        ("cleaning", "Cleaning"),
        ("hvac", "HVAC"),
        ("security", "Security"),
        ("appliance", "Appliance"),
        ("roofing", "Roofing"),
        ("landscaping", "Landscaping"),
        ("general", "General"),
        ("other", "Other"),
    ]

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
        ("emergency", "Emergency"),
    ]

    SOURCE_CHOICES = [
        ("tenant", "Tenant"),
        ("landlord", "Landlord"),
        ("manager", "Property Manager"),
        ("inspection", "Inspection"),
        ("system", "System"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("under_review", "Under Review"),
        ("approved", "Approved"),
        ("published_to_kaskazi", "Published to Kaskazi"),
        ("assigned", "Assigned"),
        ("in_progress", "In Progress"),
        ("awaiting_approval", "Awaiting Approval"),
        ("completed", "Completed"),
        ("closed", "Closed"),
        ("cancelled", "Cancelled"),
    ]

    organization = models.ForeignKey("Organization",on_delete=models.CASCADE, related_name="maintenance_tickets")
    property = models.ForeignKey(Property,on_delete=models.CASCADE,related_name="maintenance_tickets")
    building = models.ForeignKey(Building, on_delete=models.SET_NULL, null=True, blank=True, related_name="maintenance_tickets")
    unit = models.ForeignKey(Unit,on_delete=models.SET_NULL,null=True,blank=True,related_name="maintenance_tickets")
    lease = models.ForeignKey(Lease,on_delete=models.SET_NULL,null=True,blank=True,related_name="maintenance_tickets")
    reported_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="reported_maintenance_tickets")
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_maintenance_tickets")
    ticket_number = models.CharField(max_length=100,unique=True,db_index=True)
    category = models.CharField(max_length=30,choices=CATEGORY_CHOICES)
    title = models.CharField(max_length=255)
    description = models.TextField()
    priority = models.CharField(max_length=20,choices=PRIORITY_CHOICES,default="medium")
    source = models.CharField(max_length=30,choices=SOURCE_CHOICES)
    status = models.CharField(max_length=30,choices=STATUS_CHOICES,default="open")
    preferred_date = models.DateField(null=True,blank=True)
    scheduled_at = models.DateTimeField(null=True,blank=True)
    completed_at = models.DateTimeField(null=True,blank=True)
    closed_at = models.DateTimeField(null=True,blank=True)
    estimated_cost = models.DecimalField(max_digits=12, decimal_places=2,null=True,blank=True,validators=[MinValueValidator(0)])
    actual_cost = models.DecimalField(max_digits=12,decimal_places=2,null=True,blank=True,validators=[MinValueValidator(0)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)



    def __str__(self):
        return f"{self.ticket_number} - {self.title}"





class MaintenanceMedia(models.Model):
    FILE_TYPE_CHOICES = [
        ("image", "Image"),
        ("video", "Video"),
        ("document", "Document"),
        ("audio", "Audio"),
        ("other", "Other"),
    ]

    MEDIA_STAGE_CHOICES = [
        ("reported", "Reported"),
        ("before_work", "Before Work"),
        ("during_work", "During Work"),
        ("after_work", "After Work"),
    ]

    maintenance_ticket = models.ForeignKey(MaintenanceTicket, on_delete=models.CASCADE, related_name="media")
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="uploaded_maintenance_media")
    file_url = models.URLField(max_length=500,help_text="Cloudinary, S3, Azure Blob, or other file URL.")
    file_type = models.CharField(max_length=20,choices=FILE_TYPE_CHOICES,default="image",)
    media_stage = models.CharField(max_length=20,choices=MEDIA_STAGE_CHOICES,default="reported")
    caption = models.CharField(max_length=255,blank=True,default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    

    def __str__(self):
        return (f"{self.maintenance_ticket.ticket_number}")





class MaintenanceComment(models.Model):
    maintenance_ticket = models.ForeignKey(MaintenanceTicket,on_delete=models.CASCADE,related_name="comments")
    user = models.ForeignKey(User, on_delete=models.CASCADE,related_name="maintenance_comments")
    comment = models.TextField()
    is_internal = models.BooleanField(default=False,help_text="If True, only staff and property managers can view this comment.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    

    def __str__(self):
        return (
            f"{self.user} - "
            f"{self.maintenance_ticket.ticket_number}"
        )





class MaintenanceStatusHistory(models.Model):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("under_review", "Under Review"),
        ("approved", "Approved"),
        ("published_to_kaskazi", "Published to Kaskazi"),
        ("assigned", "Assigned"),
        ("in_progress", "In Progress"),
        ("awaiting_approval", "Awaiting Approval"),
        ("completed", "Completed"),
        ("closed", "Closed"),
        ("cancelled", "Cancelled"),
    ]

    maintenance_ticket = models.ForeignKey(MaintenanceTicket,on_delete=models.CASCADE,related_name="status_history")
    previous_status = models.CharField(max_length=30,choices=STATUS_CHOICES,null=True,blank=True,help_text="Previous ticket status. Null for the initial status.")
    new_status = models.CharField(max_length=30,choices=STATUS_CHOICES)
    changed_by = models.ForeignKey(User,on_delete=models.SET_NULL,null=True,blank=True,related_name="maintenance_status_changes")
    notes = models.TextField(blank=True,default="")
    created_at = models.DateTimeField(auto_now_add=True)

    

    def __str__(self):
        return (
            f"{self.maintenance_ticket.ticket_number}: "
            f"{self.previous_status or 'None'} → {self.new_status}"
        )




class MaintenanceApproval(models.Model):
    APPROVAL_TYPE_CHOICES = [
        ("manager", "Property Manager Approval"),
        ("landlord", "Landlord Approval"),
        ("finance", "Finance Approval"),
        ("tenant", "Tenant Approval"),
        ("vendor", "Vendor Approval"),
        ("completion", "Completion Approval"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]

    maintenance_ticket = models.ForeignKey(MaintenanceTicket,on_delete=models.CASCADE,related_name="approvals")
    approval_type = models.CharField(max_length=30,choices=APPROVAL_TYPE_CHOICES)
    requested_from = models.ForeignKey(User,on_delete=models.PROTECT,related_name="maintenance_approval_requests")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES,default="pending")
    comments = models.TextField(blank=True,default="")
    approved_at = models.DateTimeField(null=True,blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)



    def __str__(self):
        return (
            f"{self.maintenance_ticket.ticket_number} - "
            f"({self.status})"
        )






class MaintenanceWarranty(models.Model):
    PROVIDER_TYPE_CHOICES = [
        ("internal", "Internal Team"),
        ("contractor", "Contractor"),
        ("vendor", "Vendor"),
        ("manufacturer", "Manufacturer"),
        ("kaskazi", "Kaskazi Service Provider"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("expired", "Expired"),
        ("void", "Void"),
        ("claimed", "Claimed"),
    ]

    maintenance_ticket = models.ForeignKey(MaintenanceTicket,on_delete=models.CASCADE,related_name="warranties")
    provider_type = models.CharField(max_length=30,choices=PROVIDER_TYPE_CHOICES)
    external_provider_id = models.CharField(max_length=100,null=True,blank=True,help_text="Reference ID from an external contractor, vendor, manufacturer, or Kaskazi provider.")
    start_date = models.DateField()
    end_date = models.DateField()
    terms = models.TextField(blank=True,default="",help_text="Warranty terms, exclusions, and coverage details.")
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return (
            f"{self.maintenance_ticket.ticket_number} - "
            f"({self.status})"
        )





class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ("maintenance", "Maintenance"),
        ("payment", "Payment"),
        ("lease", "Lease"),
        ("tenant", "Tenant"),
        ("property", "Property"),
        ("invoice", "Invoice"),
        ("organization", "Organization"),
        ("system", "System"),
    )

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="notifications",
        null=True,
        blank=True,
    )

    notification_type = models.CharField(
        max_length=50,
        choices=NOTIFICATION_TYPES,
        default="system",
    )

    title = models.CharField(
        max_length=255,
    )

    message = models.TextField()

    reference_id = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )

    property = models.ForeignKey(
        "Property",
        on_delete=models.SET_NULL,
        related_name="notifications",
        null=True,
        blank=True,
    )

    is_read = models.BooleanField(
        default=False,
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "-created_at",
        ]

    def __str__(self):
        return f"{self.title} - {self.user}"





class KaskaziMaintenanceBooking(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("requested", "Requested"),
        ("accepted", "Accepted"),
        ("assigned", "Assigned"),
        ("in_progress", "In Progress"),
        ("awaiting_confirmation", "Awaiting Confirmation"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("failed", "Failed"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("unpaid", "Unpaid"),
        ("awaiting_approval", "Awaiting Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("payment_pending", "Payment Pending"),
        ("paid", "Paid"),
        ("payment_failed", "Payment Failed"),
        ("refunded", "Refunded"),
    ]

    PRICING_PERIOD_CHOICES = [
        ("day", "Daytime"),
        ("night", "Nighttime"),
    ]

    # =====================================================
    # RELATIONSHIPS
    # =====================================================

    maintenance_ticket = models.OneToOneField(
        MaintenanceTicket,
        on_delete=models.CASCADE,
        related_name="kaskazi_booking",
    )

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="kaskazi_maintenance_bookings",
    )

    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="requested_kaskazi_bookings",
        null=True,
        blank=True,
    )

    # =====================================================
    # KASKAZI REFERENCES
    # =====================================================

    external_booking_id = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
    )

    external_reference = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    external_worker_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    external_application_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    # Retained for historical compatibility.
    external_quote_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    # =====================================================
    # WORKER INFORMATION
    # =====================================================

    worker_name = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    worker_phone = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    worker_selected_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="selected_kaskazi_workers",
        null=True,
        blank=True,
    )

    worker_selected_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # SERVICE INFORMATION
    # =====================================================

    service_code = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )

    service_name = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    external_profession_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )

    profession_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    experience_level = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    experience_level_display = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    scheduled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # PLATFORM PRICING
    # =====================================================

    external_pricing_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )

    external_pricing_reference = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )

    pricing_period = models.CharField(
        max_length=20,
        choices=PRICING_PERIOD_CHOICES,
        blank=True,
        default="",
    )

    base_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0.00"))
        ],
    )

    night_surcharge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    # Estimated price before worker selection.
    quoted_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0.00"))
        ],
    )

    # Final locked platform price.
    final_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(Decimal("0.00"))
        ],
    )

    currency = models.CharField(
        max_length=10,
        default="KES",
    )

    pricing_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    price_locked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Legacy field.
    quote_accepted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # BOOKING AND PAYMENT STATUS
    # =====================================================

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="requested",
        db_index=True,
    )

    payment_status = models.CharField(
        max_length=30,
        choices=PAYMENT_STATUS_CHOICES,
        default="unpaid",
        db_index=True,
    )

    # =====================================================
    # JOB COMPLETION
    # =====================================================

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    worker_completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completion_confirmed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="confirmed_kaskazi_bookings",
        null=True,
        blank=True,
    )

    completion_confirmed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    completion_note = models.TextField(
        blank=True,
        default="",
    )

    # =====================================================
    # CANCELLATION
    # =====================================================

    cancelled_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="cancelled_kaskazi_bookings",
        null=True,
        blank=True,
    )

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    cancellation_reason = models.TextField(
        blank=True,
        default="",
    )

    # =====================================================
    # SYNCHRONIZATION
    # =====================================================

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    last_synced_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["organization", "status"],
                name="ksk_booking_org_status_idx",
            ),
            models.Index(
                fields=["organization", "payment_status"],
                name="ksk_booking_org_pay_idx",
            ),
        ]

    # =====================================================
    # VALIDATION
    # =====================================================

    def clean(self):

        super().clean()

        if (
            self.maintenance_ticket_id
            and self.organization_id
            and self.maintenance_ticket.organization_id
            != self.organization_id
        ):

            raise ValidationError({
                "organization": (
                    "The maintenance ticket belongs "
                    "to another organization."
                )
            })

        if self.price_locked_at and not self.is_price_locked:

            raise ValidationError({
                "pricing_snapshot": (
                    "The locked pricing information "
                    "is incomplete or inconsistent."
                )
            })

    # =====================================================
    # PRICING PROPERTIES
    # =====================================================

    @property
    def has_selected_worker(self):

        return bool(self.external_worker_id)

    @property
    def is_price_locked(self):

        if not (
            self.external_pricing_reference
            and self.price_locked_at
            and self.has_selected_worker
            and self.final_amount is not None
            and self.final_amount > 0
            and isinstance(self.pricing_snapshot, dict)
            and self.pricing_snapshot
        ):

            return False

        try:

            snapshot_amount = Decimal(
                str(
                    self.pricing_snapshot.get(
                        "total_amount"
                    )
                )
            )

        except (
            InvalidOperation,
            ValueError,
            TypeError,
        ):

            return False

        return (
            snapshot_amount.is_finite()
            and snapshot_amount == self.final_amount
            and self.pricing_snapshot.get("currency")
            == self.currency
            and str(
                self.pricing_snapshot.get("worker_id")
            ) == str(self.external_worker_id)
        )

    @property
    def payable_amount(self):

        if not self.is_price_locked:
            return None

        return self.final_amount

    @property
    def has_accepted_quote(self):

        # Backward compatibility with existing APIs.
        return self.is_price_locked

    # =====================================================
    # PAYMENT REQUEST PROPERTIES
    # =====================================================

    @property
    def current_payment_request(self):

        return self.payment_requests.filter(
            status__in=["pending", "approved"]
        ).order_by("-created_at", "-pk").first()

    @property
    def latest_payment_request(self):

        return self.payment_requests.order_by(
            "-created_at", "-pk"
        ).first()

    @property
    def successful_payment(self):

        return KaskaziJobPayment.objects.filter(
            payment_request__booking=self,
            status="completed",
            verified_at__isnull=False,
        ).order_by("-paid_at", "-pk").first()

    @property
    def is_paid(self):

        payment = self.successful_payment

        if not payment:

            return False

        request = payment.payment_request

        return (
            self.payment_status == "paid"
            and request.status == "approved"
            and payment.amount == request.amount
            and payment.currency == request.currency
        )

    @property
    def is_terminal(self):

        return self.status in [
            "completed",
            "cancelled",
            "failed",
        ]

    @property
    def can_request_payment(self):

        return (
            not self.is_terminal
            and self.status in ["accepted", "assigned"]
            and self.is_price_locked
            and not self.successful_payment
            and not self.current_payment_request
            and self.payment_status in [
                "unpaid",
                "rejected",
            ]
        )

    @property
    def can_make_payment(self):

        if (
            self.is_terminal
            or self.status not in ["accepted", "assigned"]
            or not self.is_price_locked
            or self.successful_payment
        ):

            return False

        request = self.current_payment_request

        if not request:

            return False

        return (
            request.status == "approved"
            and request.matches_booking_price
            and not request.payments.filter(
                status__in=[
                    "initiated",
                    "pending",
                    "completed",
                ]
            ).exists()
            and self.payment_status in [
                "approved",
                "payment_failed",
            ]
        )

    @property
    def can_start_work(self):

        payment = self.successful_payment

        return (
            self.status in ["accepted", "assigned"]
            and self.has_selected_worker
            and self.is_price_locked
            and self.is_paid
            and payment is not None
            and payment.payment_request.matches_booking_price
        )

    @property
    def can_confirm_completion(self):

        return (
            self.status == "awaiting_confirmation"
            and self.is_paid
            and self.worker_completed_at is not None
            and self.completion_confirmed_at is None
        )

    @property
    def is_completed(self):

        return self.status == "completed"

    def __str__(self):

        return (
            f"Kaskazi Booking "
            f"#{self.external_booking_id} "
            f"({self.status})"
        )


# subscriptions and packages
class SubscriptionPackage(models.Model):

    PACKAGE_TYPE_CHOICES = [
        ("property_management", "Property Management"),
        ("project_management", "Project Management"),
    ]

    BILLING_CYCLE_CHOICES = [
        ("monthly", "Monthly"),
        ("yearly", "Yearly"),
    ]

    # =====================================================
    # PACKAGE INFORMATION
    # =====================================================

    code = models.CharField(
        max_length=50,
        unique=True,
        db_index=True,
    )

    package_type = models.CharField(
        max_length=30,
        choices=PACKAGE_TYPE_CHOICES,
        default="property_management",
        db_index=True,
    )

    name = models.CharField(
        max_length=100,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    # =====================================================
    # PRICING
    # =====================================================

    monthly_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    yearly_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    is_custom_pricing = models.BooleanField(
        default=False,
        help_text="Requires contacting sales for pricing.",
    )

    is_recommended = models.BooleanField(
        default=False,
    )

    # =====================================================
    # SHARED LIMITS
    # =====================================================

    max_users = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum organization members. Null means unlimited.",
    )

    # =====================================================
    # PROPERTY MANAGEMENT LIMITS
    # =====================================================

    max_properties = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Null means unlimited.",
    )

    max_units = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Null means unlimited.",
    )

    max_portfolios = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Null means unlimited.",
    )

    # =====================================================
    # PROJECT MANAGEMENT LIMITS
    # =====================================================

    max_projects = models.PositiveIntegerField(
        null=True,
        blank=True,
        default=0,
        help_text="Maximum construction projects. Null means unlimited.",
    )

    max_workforce = models.PositiveIntegerField(
        null=True,
        blank=True,
        default=0,
        help_text="Maximum workforce members. Null means unlimited.",
    )

    # =====================================================
    # PROPERTY MANAGEMENT FEATURES
    # =====================================================

    has_maintenance = models.BooleanField(
        default=True,
    )

    has_kaskazi_integration = models.BooleanField(
        default=False,
    )

    has_owner_portal = models.BooleanField(
        default=False,
    )

    has_tenant_portal = models.BooleanField(
        default=True,
    )

    # =====================================================
    # PROJECT MANAGEMENT FEATURES
    # =====================================================

    has_project_planning = models.BooleanField(
        default=False,
    )

    has_task_management = models.BooleanField(
        default=False,
    )

    has_milestones = models.BooleanField(
        default=False,
    )

    has_site_diary = models.BooleanField(
        default=False,
    )

    has_project_schedules = models.BooleanField(
        default=False,
    )

    has_boq = models.BooleanField(
        default=False,
    )

    has_expense_management = models.BooleanField(
        default=False,
    )

    has_procurement = models.BooleanField(
        default=False,
    )

    has_workforce_management = models.BooleanField(
        default=False,
    )

    has_risk_management = models.BooleanField(
        default=False,
    )

    has_stakeholder_management = models.BooleanField(
        default=False,
    )

    has_quality_control = models.BooleanField(
        default=False,
    )

    has_document_management = models.BooleanField(
        default=False,
    )

    has_project_closeout = models.BooleanField(
        default=False,
    )

    has_off_plan_sales = models.BooleanField(
        default=False,
    )

    has_project_reports = models.BooleanField(
        default=False,
    )

    # =====================================================
    # SHARED FEATURES
    # =====================================================

    has_financial_reports = models.BooleanField(
        default=False,
    )

    has_advanced_reports = models.BooleanField(
        default=False,
    )

    has_api_access = models.BooleanField(
        default=False,
    )

    has_priority_support = models.BooleanField(
        default=False,
    )

    # =====================================================
    # PACKAGE CONFIGURATION
    # =====================================================

    is_active = models.BooleanField(
        default=True,
    )

    sort_order = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "package_type",
            "sort_order",
            "monthly_price",
        ]

        indexes = [
            models.Index(
                fields=["package_type", "is_active"],
                name="subpkg_type_active_idx",
            ),
        ]

    def __str__(self):
        return (
            f"{self.name} - "
            f"{self.get_package_type_display()}"
        )

    @property
    def is_property_management(self):
        return self.package_type == "property_management"

    @property
    def is_project_management(self):
        return self.package_type == "project_management"

    @property
    def yearly_savings(self):
        if self.is_custom_pricing:
            return 0

        return max(
            (self.monthly_price * 12) - self.yearly_price,
            0,
        )

    @property
    def yearly_discount_percentage(self):
        if self.monthly_price <= 0 or self.is_custom_pricing:
            return 0

        annual_monthly_cost = self.monthly_price * 12

        discount = (
            self.yearly_savings / annual_monthly_cost
        ) * 100

        return round(discount, 2)

    def get_price(self, billing_cycle):
        if self.is_custom_pricing:
            raise ValidationError(
                "Contact sales for custom package pricing."
            )

        if billing_cycle == "monthly":
            return self.monthly_price

        if billing_cycle == "yearly":
            return self.yearly_price

        raise ValidationError(
            "Invalid billing cycle."
        )



class OrganizationSubscription(models.Model):

    STATUS_CHOICES = [
        ("trial", "Trial"),
        ("active", "Active"),
        ("past_due", "Past Due"),
        ("expired", "Expired"),
        ("cancelled", "Cancelled"),
        ("suspended", "Suspended"),
    ]

    BILLING_CYCLE_CHOICES = [
        ("monthly", "Monthly"),
        ("yearly", "Yearly"),
    ]

    # =====================================================
    # ORGANIZATION
    # =====================================================

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )

    package = models.ForeignKey(
        SubscriptionPackage,
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )

    package_type = models.CharField(
        max_length=30,
        choices=SubscriptionPackage.PACKAGE_TYPE_CHOICES,
        default="property_management",
        db_index=True,
    )

    # =====================================================
    # SUBSCRIPTION STATUS
    # =====================================================

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="trial",
    )

    billing_cycle = models.CharField(
        max_length=20,
        choices=BILLING_CYCLE_CHOICES,
        default="monthly",
    )

    # =====================================================
    # TRIAL PERIOD
    # =====================================================

    trial_start = models.DateTimeField(
        null=True,
        blank=True,
    )

    trial_end = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # SUBSCRIPTION PERIOD
    # =====================================================

    current_period_start = models.DateTimeField(
        null=True,
        blank=True,
    )

    current_period_end = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # RENEWAL AND CANCELLATION
    # =====================================================

    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    auto_renew = models.BooleanField(
        default=False,
    )

    # =====================================================
    # TIMESTAMPS
    # =====================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "organization",
                    "package_type",
                ],
                name="unique_org_subscription_type",
            ),
        ]

        indexes = [
            models.Index(
                fields=[
                    "organization",
                    "package_type",
                    "status",
                ],
                name="orgsub_type_status_idx",
            ),
            models.Index(
                fields=[
                    "status",
                    "current_period_end",
                ],
                name="orgsub_status_period_idx",
            ),
        ]

        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.organization.name} - "
            f"{self.package.name} - "
            f"{self.get_package_type_display()}"
        )

    # =====================================================
    # VALIDATION
    # =====================================================

    def clean(self):
        super().clean()

        errors = {}

        if self.package_id:
            if self.package.package_type != self.package_type:
                errors["package"] = (
                    "The selected package does not belong "
                    "to this subscription category."
                )

        if self.trial_start and self.trial_end:
            if self.trial_end <= self.trial_start:
                errors["trial_end"] = (
                    "Trial end must be after trial start."
                )

        if (
            self.current_period_start
            and self.current_period_end
        ):
            if (
                self.current_period_end
                <= self.current_period_start
            ):
                errors["current_period_end"] = (
                    "Subscription end must be after "
                    "subscription start."
                )

        if errors:
            raise ValidationError(errors)

    # =====================================================
    # SUBSCRIPTION PROPERTIES
    # =====================================================

    @property
    def is_property_management(self):
        return self.package_type == "property_management"

    @property
    def is_project_management(self):
        return self.package_type == "project_management"

    @property
    def is_trial_active(self):
        if self.status != "trial":
            return False

        if not self.trial_end:
            return False

        now = timezone.now()

        if self.trial_start and now < self.trial_start:
            return False

        return now < self.trial_end

    @property
    def is_active_subscription(self):
        if self.status == "trial":
            return self.is_trial_active

        if self.status != "active":
            return False

        if not self.current_period_end:
            return False

        now = timezone.now()

        if (
            self.current_period_start
            and now < self.current_period_start
        ):
            return False

        return now < self.current_period_end

    @property
    def expiration_date(self):
        if self.status == "trial":
            return self.trial_end

        return self.current_period_end

    @property
    def is_expired(self):
        if self.status == "expired":
            return True

        end_date = self.expiration_date

        if not end_date:
            return False

        return timezone.now() >= end_date

    @property
    def days_remaining(self):
        if not self.is_active_subscription:
            return 0

        end_date = self.expiration_date

        if not end_date:
            return 0

        remaining = end_date - timezone.now()

        return max(
            ceil(remaining.total_seconds() / 86400),
            0,
        )

    @property
    def effective_status(self):
        if self.status in [
            "cancelled",
            "suspended",
            "past_due",
        ]:
            return self.status

        if self.is_expired:
            return "expired"

        return self.status

    # =====================================================
    # FEATURE ACCESS
    # =====================================================

    def has_feature(self, feature_name):
        if not self.is_active_subscription:
            return False

        if not feature_name.startswith("has_"):
            return False

        try:
            field = self.package._meta.get_field(
                feature_name
            )
        except models.FieldDoesNotExist:
            return False

        if not isinstance(field, models.BooleanField):
            return False

        return bool(
            getattr(self.package, feature_name, False)
        )

    # =====================================================
    # LIMIT CHECKING
    # =====================================================

    def can_add_resource(
        self,
        limit_field,
        current_count,
    ):
        if not self.is_active_subscription:
            return False

        allowed_limits = {
            "property_management": {
                "max_properties",
                "max_units",
                "max_users",
                "max_portfolios",
            },
            "project_management": {
                "max_projects",
                "max_workforce",
                "max_users",
            },
        }

        if limit_field not in allowed_limits.get(
            self.package_type, set()
        ):
            return False

        limit = getattr(
            self.package,
            limit_field,
            0,
        )

        if limit is None:
            return True

        return current_count < limit


class SubscriptionPayment(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    PAYMENT_METHOD_CHOICES = [
        ("paystack", "Paystack"),
        ("mpesa", "M-Pesa"),
        ("card", "Card"),
        ("bank", "Bank Transfer"),
        ("manual", "Manual"),
        ("other", "Other"),
    ]

    # =====================================================
    # ORGANIZATION AND SUBSCRIPTION
    # =====================================================

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="subscription_payments",
    )

    subscription = models.ForeignKey(
        OrganizationSubscription,
        on_delete=models.CASCADE,
        related_name="payments",
    )

    package = models.ForeignKey(
        SubscriptionPackage,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    package_type = models.CharField(
        max_length=30,
        choices=SubscriptionPackage.PACKAGE_TYPE_CHOICES,
        default="property_management",
        db_index=True,
    )

    # =====================================================
    # PAYMENT INFORMATION
    # =====================================================

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )

    currency = models.CharField(
        max_length=10,
        default="KES",
    )

    billing_cycle = models.CharField(
        max_length=20,
        choices=OrganizationSubscription.BILLING_CYCLE_CHOICES,
        default="monthly",
    )

    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_METHOD_CHOICES,
    )

    payment_reference = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
    )

    external_reference = models.CharField(
        max_length=255,
        blank=True,
        null=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    # =====================================================
    # SUBSCRIPTION PERIOD
    # =====================================================

    period_start = models.DateTimeField(
        null=True,
        blank=True,
    )

    period_end = models.DateTimeField(
        null=True,
        blank=True,
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # PAYMENT VERIFICATION
    # =====================================================

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    failure_reason = models.TextField(
        blank=True,
        default="",
    )

    # =====================================================
    # PACKAGE SNAPSHOT
    # =====================================================

    package_snapshot = models.JSONField(
        default=dict,
        blank=True,
        help_text=(
            "Package details at the time of payment."
        ),
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    # =====================================================
    # TIMESTAMPS
    # =====================================================

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=[
                    "organization",
                    "package_type",
                    "status",
                ],
                name="subpay_org_type_status_idx",
            ),
            models.Index(
                fields=[
                    "status",
                    "created_at",
                ],
                name="subpay_status_created_idx",
            ),
        ]

    def __str__(self):
        return self.payment_reference

    # =====================================================
    # VALIDATION
    # =====================================================

    def clean(self):
        super().clean()

        errors = {}

        if self.package_id:
            if self.package.package_type != self.package_type:
                errors["package"] = (
                    "Package category does not match "
                    "the payment category."
                )

        if self.subscription_id:
            if (
                self.subscription.organization_id
                != self.organization_id
            ):
                errors["organization"] = (
                    "Payment organization does not match "
                    "the subscription organization."
                )

            if (
                self.subscription.package_type
                != self.package_type
            ):
                errors["subscription"] = (
                    "Subscription category does not match "
                    "the payment category."
                )

        if self.period_start and self.period_end:
            if self.period_end <= self.period_start:
                errors["period_end"] = (
                    "Period end must be after period start."
                )

        if errors:
            raise ValidationError(errors)

    # =====================================================
    # PAYMENT PROPERTIES
    # =====================================================

    @property
    def is_completed(self):
        return self.status == "completed"

    @property
    def is_pending(self):
        return self.status == "pending"

    @property
    def is_failed(self):
        return self.status == "failed"

    @property
    def is_verified(self):
        return (
            self.status == "completed"
            and self.verified_at is not None
        )

    @property
    def is_project_management(self):
        return self.package_type == "project_management"

    @property
    def is_property_management(self):
        return self.package_type == "property_management"


# project management

# ============================================================
# CONSTRUCTION PROJECT
# ============================================================

class ConstructionProject(models.Model):

    PROJECT_TYPE_CHOICES = [
        ("new_construction", "New Construction"),
        ("renovation", "Renovation"),
        ("extension", "Extension"),
        ("fit_out", "Fit Out"),
        ("infrastructure", "Infrastructure"),
        ("residential", "Residential"),
        ("commercial", "Commercial"),
        ("industrial", "Industrial"),
        ("mixed_use", "Mixed Use"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("planning", "Planning"),
        ("pending_approval", "Pending Approval"),
        ("approved", "Approved"),
        ("in_progress", "In Progress"),
        ("on_hold", "On Hold"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="construction_projects",
    )

    property = models.ForeignKey(
        Property,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="construction_projects",
        help_text="Optional property linked to this construction project.",
    )

    project_code = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
    )

    name = models.CharField(
        max_length=255,
    )

    project_type = models.CharField(
        max_length=50,
        choices=PROJECT_TYPE_CHOICES,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    start_date = models.DateField(
        null=True,
        blank=True,
    )

    expected_end_date = models.DateField(
        null=True,
        blank=True,
    )

    actual_end_date = models.DateField(
        null=True,
        blank=True,
    )

    approved_budget = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(Decimal("0.00"))
        ],
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="planning",
        db_index=True,
    )

    project_manager = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_construction_projects",
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_construction_projects",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "-created_at"
        ]

        indexes = [
            models.Index(
                fields=[
                    "organization",
                    "status",
                ]
            ),
            models.Index(
                fields=[
                    "project_manager",
                    "status",
                ]
            ),
        ]

    def __str__(self):
        return (
            f"{self.project_code} - "
            f"{self.name}"
        )


# ============================================================
# PROJECT PHASE
# ============================================================

class ProjectPhase(models.Model):

    STATUS_CHOICES = [
        ("not_started", "Not Started"),
        ("in_progress", "In Progress"),
        ("on_hold", "On Hold"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="phases",
    )

    name = models.CharField(
        max_length=255,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    sequence = models.PositiveIntegerField(
        default=1,
    )

    start_date = models.DateField(
        null=True,
        blank=True,
    )

    end_date = models.DateField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="not_started",
        db_index=True,
    )

    completion_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(Decimal("0.00")),
            MaxValueValidator(Decimal("100.00")),
        ],
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "sequence"
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "project",
                    "sequence",
                ],
                name=
                    "unique_project_phase_sequence",
            ),
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.name}"
        )


# ============================================================
# PROJECT MILESTONE
# ============================================================

class ProjectMilestone(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("overdue", "Overdue"),
        ("cancelled", "Cancelled"),
    ]

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="milestones",
    )

    phase = models.ForeignKey(
        ProjectPhase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="milestones",
    )

    name = models.CharField(
        max_length=255,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    due_date = models.DateField(
        null=True,
        blank=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="pending",
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "due_date",
            "id",
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.name}"
        )


# ============================================================
# PROJECT TASK
# ============================================================

class ProjectTask(models.Model):

    PRIORITY_CHOICES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("urgent", "Urgent"),
        ("critical", "Critical"),
    ]

    STATUS_CHOICES = [
        ("todo", "To Do"),
        ("in_progress", "In Progress"),
        ("blocked", "Blocked"),
        ("under_review", "Under Review"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="tasks",
    )

    phase = models.ForeignKey(
        ProjectPhase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
    )

    parent_task = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subtasks",
    )

    title = models.CharField(
        max_length=255,
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_project_tasks",
    )

    start_date = models.DateField(
        null=True,
        blank=True,
    )

    due_date = models.DateField(
        null=True,
        blank=True,
    )

    priority = models.CharField(
        max_length=20,
        choices=PRIORITY_CHOICES,
        default="medium",
        db_index=True,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="todo",
        db_index=True,
    )

    completion_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(Decimal("0.00")),
            MaxValueValidator(Decimal("100.00")),
        ],
    )

    estimated_cost = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(
                Decimal("0.00")
            )
        ],
    )

    actual_cost = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[
            MinValueValidator(
                Decimal("0.00")
            )
        ],
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_project_tasks",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "-created_at"
        ]

        indexes = [
            models.Index(
                fields=[
                    "project",
                    "status",
                ]
            ),
            models.Index(
                fields=[
                    "assigned_to",
                    "status",
                ]
            ),
            models.Index(
                fields=[
                    "due_date",
                    "status",
                ]
            ),
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.title}"
        )


# ============================================================
# PROJECT TASK DEPENDENCY
# ============================================================

class ProjectTaskDependency(models.Model):

    DEPENDENCY_TYPE_CHOICES = [
        (
            "finish_to_start",
            "Finish to Start"
        ),
        (
            "start_to_start",
            "Start to Start"
        ),
        (
            "finish_to_finish",
            "Finish to Finish"
        ),
        (
            "start_to_finish",
            "Start to Finish"
        ),
    ]

    task = models.ForeignKey(
        ProjectTask,
        on_delete=models.CASCADE,
        related_name="dependencies",
    )

    depends_on_task = models.ForeignKey(
        ProjectTask,
        on_delete=models.CASCADE,
        related_name="dependent_tasks",
    )

    dependency_type = models.CharField(
        max_length=30,
        choices=DEPENDENCY_TYPE_CHOICES,
        default="finish_to_start",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "task",
                    "depends_on_task",
                ],
                name=
                    "unique_project_task_dependency",
            ),
        ]

    def __str__(self):
        return (
            f"{self.task.title} depends on "
            f"{self.depends_on_task.title}"
        )




class ProjectBudget(models.Model):
    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="budget_allocations",
    )
    phase = models.ForeignKey(
        "ProjectPhase",
        on_delete=models.PROTECT,
        related_name="budget_allocations",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200)
    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.project_id} - {self.name}"


class ProjectExpense(models.Model):
    CATEGORY_CHOICES = [
        ("materials", "Materials"),
        ("labour", "Labour"),
        ("equipment", "Equipment"),
        ("transport", "Transport"),
        ("permits", "Permits & Approvals"),
        ("professional_fees", "Professional Fees"),
        ("utilities", "Utilities"),
        ("subcontractors", "Subcontractors"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("paid", "Paid"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="expenses",
    )
    budget = models.ForeignKey(
        ProjectBudget,
        on_delete=models.PROTECT,
        related_name="expenses",
    )
    phase = models.ForeignKey(
        "ProjectPhase",
        on_delete=models.PROTECT,
        related_name="expenses",
        null=True,
        blank=True,
    )
    boq_item = models.ForeignKey(
        "BOQItem",
        on_delete=models.PROTECT,
        related_name="project_expenses",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default="other",
    )
    amount = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    expense_date = models.DateField()
    vendor = models.CharField(max_length=200, blank=True)
    payment_reference = models.CharField(
        max_length=150, blank=True
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft",
    )
    created_by = models.ForeignKey(
        "User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_project_expenses",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-expense_date", "-id"]

    def __str__(self):
        return f"{self.title} - {self.amount}"



# ============================================================
# BILL OF QUANTITIES ITEM
# ============================================================



class BOQSection(models.Model):
    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="boq_sections"
    )
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    sequence = models.PositiveIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sequence", "id"]

    def __str__(self):
        return f"{self.project_id} - {self.name}"


class BOQItem(models.Model):
    UNIT_CHOICES = [
        ("m", "Metres"),
        ("m2", "Square Metres"),
        ("m3", "Cubic Metres"),
        ("kg", "Kilograms"),
        ("ton", "Tonnes"),
        ("pcs", "Pieces"),
        ("bags", "Bags"),
        ("litres", "Litres"),
        ("lot", "Lump Sum"),
        ("days", "Days"),
        ("hours", "Hours"),
    ]

    section = models.ForeignKey(
        BOQSection,
        on_delete=models.CASCADE,
        related_name="items"
    )
    item_code = models.CharField(
        max_length=50,
        blank=True
    )
    description = models.TextField()
    unit = models.CharField(
        max_length=20,
        choices=UNIT_CHOICES,
        default="pcs"
    )
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        default=0
    )
    unit_rate = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0
    )
    actual_cost = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def estimated_cost(self):
        return (
            self.quantity * self.unit_rate
        ).quantize(Decimal("0.01"))

    @property
    def variance(self):
        return (
            self.estimated_cost - self.actual_cost
        ).quantize(Decimal("0.01"))

    def __str__(self):
        return self.description[:100]


# ============================================================
# CONTRACTOR
# ============================================================

class Contractor(models.Model):

    CATEGORY_CHOICES = [
        ("general", "General Contractor"),
        ("electrical", "Electrical Contractor"),
        ("plumbing", "Plumbing Contractor"),
        ("civil", "Civil Works"),
        ("structural", "Structural Works"),
        ("mechanical", "Mechanical"),
        ("painting", "Painting"),
        ("roofing", "Roofing"),
        ("landscaping", "Landscaping"),
        ("supplier", "Supplier"),
        ("consultant", "Consultant"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("suspended", "Suspended"),
        ("blacklisted", "Blacklisted"),
    ]

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="contractors",
    )

    name = models.CharField(
        max_length=255,
    )

    registration_number = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    kra_pin = models.CharField(
        max_length=50,
        null=True,
        blank=True,
    )

    email = models.EmailField(
        blank=True,
        default="",
    )

    phone_number = models.CharField(
        max_length=30,
        blank=True,
        default="",
    )

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        default="general",
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="active",
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "name"
        ]

    def __str__(self):
        return self.name


# ============================================================
# PROJECT CONTRACTOR
# ============================================================

class ProjectContractor(models.Model):

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("active", "Active"),
        ("on_hold", "On Hold"),
        ("completed", "Completed"),
        ("terminated", "Terminated"),
        ("cancelled", "Cancelled"),
    ]

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="project_contractors",
    )

    contractor = models.ForeignKey(
        Contractor,
        on_delete=models.PROTECT,
        related_name="project_contracts",
    )

    contract_reference = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
    )

    scope = models.TextField(
        blank=True,
        default="",
    )

    contract_amount = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(
                Decimal("0.00")
            )
        ],
    )

    start_date = models.DateField(
        null=True,
        blank=True,
    )

    end_date = models.DateField(
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="draft",
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "project",
                    "contractor",
                    "contract_reference",
                ],
                name=
                    "unique_project_contractor_contract",
            ),
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.contractor.name}"
        )


# ============================================================
# SITE DIARY
# ============================================================

class SiteDiary(models.Model):

    WEATHER_CHOICES = [
        ("sunny", "Sunny"),
        ("cloudy", "Cloudy"),
        ("rainy", "Rainy"),
        ("stormy", "Stormy"),
        ("windy", "Windy"),
        ("mixed", "Mixed"),
        ("other", "Other"),
    ]

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="site_diaries",
    )

    entry_date = models.DateField(
        db_index=True,
    )

    weather = models.CharField(
        max_length=30,
        choices=WEATHER_CHOICES,
        null=True,
        blank=True,
    )

    workers_present = models.PositiveIntegerField(
        default=0,
    )

    work_completed = models.TextField(
        blank=True,
        default="",
    )

    materials_received = models.TextField(
        blank=True,
        default="",
    )

    equipment_used = models.TextField(
        blank=True,
        default="",
    )

    issues = models.TextField(
        blank=True,
        default="",
    )

    notes = models.TextField(
        blank=True,
        default="",
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="created_site_diaries",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "-entry_date",
            "-created_at",
        ]

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "project",
                    "entry_date",
                ],
                name=
                    "unique_project_site_diary_date",
            ),
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.entry_date}"
        )


# ============================================================
# SITE DIARY MEDIA
# ============================================================

class SiteDiaryMedia(models.Model):

    FILE_TYPE_CHOICES = [
        ("image", "Image"),
        ("video", "Video"),
        ("document", "Document"),
        ("other", "Other"),
    ]

    site_diary = models.ForeignKey(
        SiteDiary,
        on_delete=models.CASCADE,
        related_name="media",
    )

    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_site_diary_media",
    )

    file_url = models.URLField(
        max_length=500,
    )

    file_type = models.CharField(
        max_length=20,
        choices=FILE_TYPE_CHOICES,
        default="image",
    )

    caption = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return (
            f"{self.site_diary.project.project_code} - "
            f"{self.file_type}"
        )


# ============================================================
# PROJECT RISK
# ============================================================

class ProjectRisk(models.Model):

    LIKELIHOOD_CHOICES = [
        ("rare", "Rare"),
        ("unlikely", "Unlikely"),
        ("possible", "Possible"),
        ("likely", "Likely"),
        ("almost_certain", "Almost Certain"),
    ]

    IMPACT_CHOICES = [
        ("insignificant", "Insignificant"),
        ("minor", "Minor"),
        ("moderate", "Moderate"),
        ("major", "Major"),
        ("severe", "Severe"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("monitoring", "Monitoring"),
        ("mitigated", "Mitigated"),
        ("closed", "Closed"),
        ("accepted", "Accepted"),
    ]

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="risks",
    )

    title = models.CharField(
        max_length=255,
    )

    description = models.TextField()

    likelihood = models.CharField(
        max_length=30,
        choices=LIKELIHOOD_CHOICES,
    )

    impact = models.CharField(
        max_length=30,
        choices=IMPACT_CHOICES,
    )

    risk_score = models.PositiveIntegerField(
        default=1,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(25),
        ],
    )

    mitigation = models.TextField(
        blank=True,
        default="",
    )

    owner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_project_risks",
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="open",
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = [
            "-risk_score",
            "-created_at",
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.title}"
        )


# ============================================================
# PROJECT PROGRESS UPDATE
# ============================================================

class ProjectProgressUpdate(models.Model):

    project = models.ForeignKey(
        ConstructionProject,
        on_delete=models.CASCADE,
        related_name="progress_updates",
    )

    phase = models.ForeignKey(
        ProjectPhase,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="progress_updates",
    )

    task = models.ForeignKey(
        ProjectTask,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="progress_updates",
    )

    completion_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[
            MinValueValidator(
                Decimal("0.00")
            ),
            MaxValueValidator(
                Decimal("100.00")
            ),
        ],
    )

    summary = models.TextField()

    reported_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="project_progress_reports",
    )

    reported_at = models.DateTimeField(
        auto_now_add=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = [
            "-reported_at"
        ]

        indexes = [
            models.Index(
                fields=[
                    "project",
                    "reported_at",
                ]
            ),
        ]

    def __str__(self):
        return (
            f"{self.project.project_code} - "
            f"{self.completion_percentage}%"
        )



# ============================================================
# PROJECT DOCUMENTS
# ============================================================
class ProjectDocument(models.Model):
    CATEGORY_CHOICES = [
        ("drawing", "Drawings"),
        ("contract", "Contracts"),
        ("permit", "Permits"),
        ("boq", "Bill of Quantities"),
        ("report", "Reports"),
        ("certificate", "Certificates"),
        ("invoice", "Invoices"),
        ("schedule", "Schedules"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("under_review", "Under Review"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="project_documents",
    )
    title = models.CharField(max_length=255)
    document_number = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default="other",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="draft",
    )

    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_project_documents",
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_project_documents",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class ProjectDocumentVersion(models.Model):
    document = models.ForeignKey(
        ProjectDocument,
        on_delete=models.CASCADE,
        related_name="versions",
    )

    version_number = models.PositiveIntegerField()

    # Cloudinary identifiers, not a local FileField.
    cloudinary_public_id = models.CharField(
        max_length=500,
        unique=True,
    )
    cloudinary_resource_type = models.CharField(
        max_length=20,
        default="raw",
    )
    cloudinary_delivery_type = models.CharField(
        max_length=30,
        default="authenticated",
    )
    original_filename = models.CharField(max_length=255)
    file_size = models.PositiveBigIntegerField(default=0)
    file_format = models.CharField(max_length=20, blank=True)

    change_notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "version_number"],
                name="unique_project_document_version",
            )
        ]

    def __str__(self):
        return f"{self.document.title} v{self.version_number}"



# ============================================================
# PROJECT SCHEDULE ACTIVITY
# ============================================================


class ProjectScheduleActivity(models.Model):
    STATUS_CHOICES = [
        ("not_started", "Not Started"),
        ("in_progress", "In Progress"),
        ("on_hold", "On Hold"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="schedule_activities",
    )
    phase = models.ForeignKey(
        "ProjectPhase",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="schedule_activities",
    )
    task = models.ForeignKey(
        "ProjectTask",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="schedule_activities",
    )
    milestone = models.ForeignKey(
        "ProjectMilestone",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="schedule_activities",
    )
    predecessor = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="successors",
    )

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    start_date = models.DateField()
    end_date = models.DateField()
    actual_end_date = models.DateField(null=True, blank=True)
    sequence = models.PositiveIntegerField(default=1)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="not_started",
    )
    completion_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )
    is_critical = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sequence", "start_date", "id"]
        indexes = [
            models.Index(fields=["project", "start_date"]),
            models.Index(fields=["project", "end_date"]),
        ]

    def __str__(self):
        return f"{self.project.name} - {self.name}"



# ============================================================
# PROCUREMENT MODELS    
# ==========================================================


class ProcurementSupplier(models.Model):
    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="procurement_suppliers",
    )
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    kra_pin = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ProcurementMaterial(models.Model):
    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="procurement_materials",
    )
    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=100)
    unit = models.CharField(max_length=30, default="pcs")
    category = models.CharField(max_length=100, blank=True)
    description = models.TextField(blank=True)
    estimated_unit_price = models.DecimalField(
        max_digits=14, decimal_places=2, default=0
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "sku"],
                name="unique_procurement_material_sku",
            )
        ]

    def __str__(self):
        return self.name


class ProcurementPurchaseOrder(models.Model):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("partially_received", "Partially Received"),
        ("received", "Received"),
        ("cancelled", "Cancelled"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.PROTECT,
        related_name="procurement_orders",
    )
    supplier = models.ForeignKey(
        ProcurementSupplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    order_number = models.CharField(
        max_length=80, unique=True, db_index=True
    )
    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="draft",
    )
    order_date = models.DateField()
    expected_delivery_date = models.DateField(
        null=True, blank=True
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_procurement_orders",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_procurement_orders",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def total_amount(self):
        return sum(
            (item.total_amount for item in self.items.all()),
            Decimal("0.00"),
        )


class ProcurementOrderItem(models.Model):
    order = models.ForeignKey(
        ProcurementPurchaseOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    material = models.ForeignKey(
        ProcurementMaterial,
        on_delete=models.PROTECT,
    )
    boq_item = models.ForeignKey(
        "BOQItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="procurement_lines",
    )
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    unit_price = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )

    @property
    def total_amount(self):
        return self.quantity * self.unit_price


class ProcurementDelivery(models.Model):
    order = models.ForeignKey(
        ProcurementPurchaseOrder,
        on_delete=models.PROTECT,
        related_name="deliveries",
    )
    delivery_number = models.CharField(
        max_length=100, blank=True
    )
    delivery_date = models.DateField()
    notes = models.TextField(blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)


class ProcurementDeliveryItem(models.Model):
    delivery = models.ForeignKey(
        ProcurementDelivery,
        on_delete=models.CASCADE,
        related_name="items",
    )
    order_item = models.ForeignKey(
        ProcurementOrderItem,
        on_delete=models.PROTECT,
        related_name="received_items",
    )
    quantity_received = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )


class ProcurementMaterialIssue(models.Model):
    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.PROTECT,
        related_name="material_issues",
    )
    material = models.ForeignKey(
        ProcurementMaterial,
        on_delete=models.PROTECT,
    )
    quantity = models.DecimalField(
        max_digits=14,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    issued_to = models.CharField(max_length=255)
    purpose = models.TextField(blank=True)
    issue_date = models.DateField()
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)



# ============================================================
# WORKFORCE MODELS
# ============================================================

class WorkforceSubcontractor(models.Model):
    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="workforce_subcontractors",
    )
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    trade = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    kra_pin = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class WorkforceWorker(models.Model):
    EMPLOYMENT_TYPES = [
        ("casual", "Casual"),
        ("contract", "Contract"),
        ("permanent", "Permanent"),
        ("subcontracted", "Subcontracted"),
    ]

    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="workforce_workers",
    )
    subcontractor = models.ForeignKey(
        WorkforceSubcontractor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workers",
    )
    worker_code = models.CharField(max_length=50)
    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)
    trade = models.CharField(max_length=100)
    employment_type = models.CharField(
        max_length=20,
        choices=EMPLOYMENT_TYPES,
        default="casual",
    )
    default_daily_rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(Decimal("0"))],
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "worker_code"],
                name="unique_workforce_worker_code",
            )
        ]

    def __str__(self):
        return self.full_name


class WorkforceAssignment(models.Model):
    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.PROTECT,
        related_name="workforce_assignments",
    )
    worker = models.ForeignKey(
        WorkforceWorker,
        on_delete=models.PROTECT,
        related_name="project_assignments",
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    daily_rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["project", "worker"],
                condition=Q(is_active=True),
                name="unique_active_workforce_assignment",
            )
        ]


class WorkforceAttendance(models.Model):
    STATUSES = [
        ("present", "Present"),
        ("half_day", "Half Day"),
        ("absent", "Absent"),
        ("leave", "On Leave"),
    ]

    assignment = models.ForeignKey(
        WorkforceAssignment,
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )
    date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=STATUSES,
    )
    daily_rate_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["assignment", "date"],
                name="unique_workforce_attendance_day",
            )
        ]

    @property
    def earned_amount(self):
        factors = {
            "present": Decimal("1"),
            "half_day": Decimal("0.5"),
            "absent": Decimal("0"),
            "leave": Decimal("0"),
        }
        return (
            self.daily_rate_snapshot *
            factors.get(self.status, Decimal("0"))
        )


class WorkforceTask(models.Model):
    STATUSES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    assignment = models.ForeignKey(
        WorkforceAssignment,
        on_delete=models.PROTECT,
        related_name="work_tasks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="pending",
    )
    created_at = models.DateTimeField(auto_now_add=True)


class WorkforcePayment(models.Model):
    assignment = models.ForeignKey(
        WorkforceAssignment,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_date = models.DateField()
    payment_method = models.CharField(
        max_length=30,
        choices=[
            ("cash", "Cash"),
            ("mpesa", "M-Pesa"),
            ("bank", "Bank Transfer"),
        ],
    )
    reference = models.CharField(max_length=150, blank=True)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)



# quality inspection

class QualityInspection(models.Model):
    STATUSES = [
        ("draft", "Draft"),
        ("in_progress", "In Progress"),
        ("submitted", "Submitted"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="quality_inspections",
    )
    phase = models.ForeignKey(
        "ProjectPhase",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255)
    inspection_number = models.CharField(
        max_length=50, unique=True
    )
    location = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    scheduled_date = models.DateField()
    inspected_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="draft",
    )
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_quality_inspections",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_quality_inspections",
    )
    review_notes = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_quality_inspections",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class QualityChecklistItem(models.Model):
    RESULTS = [
        ("pending", "Pending"),
        ("pass", "Pass"),
        ("fail", "Fail"),
        ("na", "Not Applicable"),
    ]

    inspection = models.ForeignKey(
        QualityInspection,
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )
    title = models.CharField(max_length=255)
    result = models.CharField(
        max_length=20,
        choices=RESULTS,
        default="pending",
    )
    remarks = models.TextField(blank=True)
    sequence = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sequence", "id"]


class QualityDefect(models.Model):
    SEVERITIES = [
        ("low", "Low"),
        ("medium", "Medium"),
        ("high", "High"),
        ("critical", "Critical"),
    ]
    STATUSES = [
        ("open", "Open"),
        ("in_progress", "In Progress"),
        ("resolved", "Resolved"),
        ("verified", "Verified"),
    ]

    inspection = models.ForeignKey(
        QualityInspection,
        on_delete=models.CASCADE,
        related_name="defects",
    )
    checklist_item = models.ForeignKey(
        QualityChecklistItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    severity = models.CharField(
        max_length=20,
        choices=SEVERITIES,
        default="medium",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUSES,
        default="open",
    )
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_quality_defects",
    )
    due_date = models.DateField(null=True, blank=True)
    corrective_action = models.TextField(blank=True)
    verification_notes = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_quality_defects",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class QualityEvidence(models.Model):
    inspection = models.ForeignKey(
        QualityInspection,
        on_delete=models.CASCADE,
        related_name="evidence",
    )
    defect = models.ForeignKey(
        QualityDefect,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="evidence",
    )
    cloudinary_public_id = models.CharField(max_length=500)
    resource_type = models.CharField(max_length=20, default="image")
    file_url = models.URLField(max_length=1500)
    caption = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)




class PlatformSetting(models.Model):
    """
    Singleton platform configuration.
    Only one record (pk=1) is used.
    """

    id = models.PositiveSmallIntegerField(
        primary_key=True,
        default=1,
        editable=False,
    )

    general = models.JSONField(default=dict, blank=True)
    branding = models.JSONField(default=dict, blank=True)
    subscriptions = models.JSONField(default=dict, blank=True)
    payments = models.JSONField(default=dict, blank=True)
    notifications = models.JSONField(default=dict, blank=True)
    security = models.JSONField(default=dict, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "UNIT Platform Settings"





class ProjectStakeholder(models.Model):
    ROLE_CHOICES = [
        ("client", "Client / Project Owner"),
        ("project_manager", "Project Manager"),
        ("architect", "Architect"),
        ("engineer", "Engineer"),
        ("quantity_surveyor", "Quantity Surveyor"),
        ("contractor", "Contractor"),
        ("subcontractor", "Subcontractor"),
        ("consultant", "Consultant"),
        ("supplier", "Supplier"),
        ("investor", "Investor"),
        ("government", "Government / Regulator"),
        ("community", "Community Representative"),
        ("other", "Other"),
    ]

    TYPE_CHOICES = [
        ("internal", "Internal"),
        ("external", "External"),
    ]

    STATUS_CHOICES = [
        ("active", "Active"),
        ("inactive", "Inactive"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="stakeholders",
    )
    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="project_stakeholders",
    )
    user = models.ForeignKey(
        "User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_stakeholder_records",
    )

    name = models.CharField(max_length=255)
    company = models.CharField(max_length=255, blank=True)
    role = models.CharField(
        max_length=40,
        choices=ROLE_CHOICES,
        default="other",
    )
    stakeholder_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
        default="external",
    )
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=30, blank=True)
    responsibilities = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active",
    )
    is_primary_contact = models.BooleanField(default=False)

    created_by = models.ForeignKey(
        "User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_project_stakeholders",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(fields=["project", "status"]),
            models.Index(fields=["organization", "role"]),
        ]

    def __str__(self):
        return f"{self.name} - {self.project.name}"





class ProjectRiskIssue(models.Model):
    TYPE_CHOICES = [
        ("risk", "Risk"),
        ("issue", "Issue"),
    ]

    CATEGORY_CHOICES = [
        ("safety", "Health & Safety"),
        ("financial", "Financial"),
        ("schedule", "Schedule"),
        ("technical", "Technical"),
        ("quality", "Quality"),
        ("environmental", "Environmental"),
        ("legal", "Legal & Compliance"),
        ("procurement", "Procurement"),
        ("workforce", "Workforce"),
        ("stakeholder", "Stakeholder"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("open", "Open"),
        ("monitoring", "Monitoring"),
        ("in_progress", "In Progress"),
        ("mitigated", "Mitigated"),
        ("resolved", "Resolved"),
        ("closed", "Closed"),
    ]

    project = models.ForeignKey(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="risk_issues",
    )
    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="project_risk_issues",
    )
    stakeholder = models.ForeignKey(
        "ProjectStakeholder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_risk_issues",
    )

    reference = models.CharField(
        max_length=50,
        unique=True,
        editable=False,
    )
    item_type = models.CharField(
        max_length=10,
        choices=TYPE_CHOICES,
        default="risk",
    )
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default="other",
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    likelihood = models.PositiveSmallIntegerField(
        default=3,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
    )
    impact = models.PositiveSmallIntegerField(
        default=3,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5),
        ],
    )
    mitigation_plan = models.TextField(blank=True)
    resolution_notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="open",
    )
    target_date = models.DateField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_project_risk_issues",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "item_type", "status"]),
            models.Index(fields=["organization", "created_at"]),
        ]

    @property
    def risk_score(self):
        return self.likelihood * self.impact

    @property
    def severity(self):
        if self.risk_score >= 15:
            return "high"
        if self.risk_score >= 8:
            return "medium"
        return "low"

    def __str__(self):
        return f"{self.reference} - {self.title}"






# ============================================================
# PROJECT HANDOVER
# ============================================================

class ProjectHandover(models.Model):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("in_progress", "In Progress"),
        ("ready_for_review", "Ready for Review"),
        ("accepted", "Client Accepted"),
        ("handed_over", "Handed Over"),
        ("rejected", "Rejected"),
    ]

    project = models.OneToOneField(
        "ConstructionProject",
        on_delete=models.CASCADE,
        related_name="handover",
    )
    organization = models.ForeignKey(
        "Organization",
        on_delete=models.CASCADE,
        related_name="project_handovers",
    )

    client = models.ForeignKey(
        "ProjectStakeholder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="client_handovers",
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="draft",
        db_index=True,
    )

    target_handover_date = models.DateField(
        null=True,
        blank=True,
    )
    actual_handover_date = models.DateField(
        null=True,
        blank=True,
    )

    review_notes = models.TextField(blank=True)
    handover_notes = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_project_handovers",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.project.name} - {self.status}"


# ============================================================
# HANDOVER CHECKLIST
# ============================================================

class HandoverChecklistItem(models.Model):
    CATEGORY_CHOICES = [
        ("construction", "Construction Completion"),
        ("inspection", "Final Inspections"),
        ("documentation", "Documentation"),
        ("safety", "Safety & Compliance"),
        ("utilities", "Utilities & Services"),
        ("keys", "Keys & Access"),
        ("training", "Client Training"),
        ("other", "Other"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
        ("not_applicable", "Not Applicable"),
    ]

    handover = models.ForeignKey(
        "ProjectHandover",
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default="other",
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_handover_items",
    )

    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="completed_handover_items",
    )

    notes = models.TextField(blank=True)
    sequence = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sequence", "id"]

    def __str__(self):
        return self.title


# ============================================================
# HANDOVER DOCUMENT REFERENCES
# ============================================================

class HandoverDocument(models.Model):
    CATEGORY_CHOICES = [
        ("completion_certificate", "Completion Certificate"),
        ("occupancy_certificate", "Occupancy Certificate"),
        ("as_built_drawing", "As-Built Drawing"),
        ("warranty", "Warranty"),
        ("manual", "Operation & Maintenance Manual"),
        ("inspection_report", "Inspection Report"),
        ("compliance", "Compliance Document"),
        ("other", "Other"),
    ]

    handover = models.ForeignKey(
        "ProjectHandover",
        on_delete=models.CASCADE,
        related_name="handover_documents",
    )

    # Reuse the existing project document storage/version system.
    document = models.ForeignKey(
        "ProjectDocument",
        on_delete=models.PROTECT,
        related_name="handover_references",
    )

    category = models.CharField(
        max_length=40,
        choices=CATEGORY_CHOICES,
        default="other",
    )

    is_required = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["handover", "document"],
                name="unique_handover_document",
            ),
        ]

    def __str__(self):
        return self.document.title


# ============================================================
# HANDOVER INSPECTION REFERENCES
# ============================================================

class HandoverInspection(models.Model):
    handover = models.ForeignKey(
        "ProjectHandover",
        on_delete=models.CASCADE,
        related_name="handover_inspections",
    )

    inspection = models.ForeignKey(
        "QualityInspection",
        on_delete=models.PROTECT,
        related_name="handover_references",
    )

    is_required = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["handover", "inspection"],
                name="unique_handover_inspection",
            ),
        ]


# ============================================================
# CLIENT ACCEPTANCE HISTORY
# ============================================================

class HandoverAcceptance(models.Model):
    DECISION_CHOICES = [
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
        ("changes_requested", "Changes Requested"),
    ]

    handover = models.ForeignKey(
        "ProjectHandover",
        on_delete=models.CASCADE,
        related_name="acceptance_records",
    )

    client = models.ForeignKey(
        "ProjectStakeholder",
        on_delete=models.PROTECT,
        related_name="handover_acceptances",
    )

    decision = models.CharField(
        max_length=30,
        choices=DECISION_CHOICES,
    )

    comments = models.TextField(blank=True)

    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="recorded_handover_acceptances",
    )

    decided_at = models.DateTimeField(
        default=timezone.now,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-decided_at", "-id"]

    def __str__(self):
        return f"{self.client.name} - {self.decision}"




MONEY_ZERO = Decimal('0.00')


class OffPlanUnit(models.Model):
    STATUS = [('available','Available'),('reserved','Reserved'),('under_contract','Under Contract'),('sold','Sold'),('handed_over','Handed Over'),('withdrawn','Withdrawn')]
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='offplan_units')
    project = models.ForeignKey('ConstructionProject', on_delete=models.CASCADE, related_name='offplan_units')
    unit = models.OneToOneField('Unit', on_delete=models.PROTECT, related_name='offplan_listing')
    listing_price = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(MONEY_ZERO)])
    currency = models.CharField(max_length=3, default='KES')
    minimum_booking_amount = models.DecimalField(max_digits=16, decimal_places=2, default=MONEY_ZERO, validators=[MinValueValidator(MONEY_ZERO)])
    construction_progress = models.DecimalField(max_digits=5, decimal_places=2, default=MONEY_ZERO, validators=[MinValueValidator(0), MaxValueValidator(100)])
    expected_completion_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=24, choices=STATUS, default='available', db_index=True)
    is_published = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_offplan_units')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        errors = {}
        if self.project_id and self.organization_id and self.project.organization_id != self.organization_id:
            errors['organization'] = 'Organization must match the project.'
        if self.unit_id and self.project_id:
            if not self.project.property_id:
                errors['project'] = 'Link the construction project to a property first.'
            elif self.unit.property_id != self.project.property_id:
                errors['unit'] = 'Unit must belong to the project property.'
        if self.minimum_booking_amount is not None and self.listing_price is not None and self.minimum_booking_amount > self.listing_price:
            errors['minimum_booking_amount'] = 'Booking amount cannot exceed listing price.'
        if errors: raise ValidationError(errors)

    def __str__(self): return f'{self.project.project_code} - {self.unit.unit_code}'


class OffPlanBuyer(models.Model):
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='offplan_buyers')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='offplan_buyer_profiles')
    full_name = models.CharField(max_length=255)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=30)
    id_number = models.CharField(max_length=100, blank=True)
    kra_pin = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_offplan_buyers')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization','user'], condition=Q(user__isnull=False), name='offplan_unique_org_buyer_user')]

    def __str__(self): return self.full_name


class OffPlanLead(models.Model):
    STATUS = [('new','New'),('contacted','Contacted'),('qualified','Qualified'),('viewing','Viewing'),('negotiating','Negotiating'),('converted','Converted'),('lost','Lost')]
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='offplan_leads')
    project = models.ForeignKey('ConstructionProject', on_delete=models.CASCADE, related_name='offplan_leads')
    offplan_unit = models.ForeignKey('OffPlanUnit', null=True, blank=True, on_delete=models.SET_NULL, related_name='leads')
    buyer = models.ForeignKey('OffPlanBuyer', null=True, blank=True, on_delete=models.SET_NULL, related_name='leads')
    contact_name = models.CharField(max_length=255)
    contact_phone = models.CharField(max_length=30)
    contact_email = models.EmailField(blank=True)
    source = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default='new')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_offplan_leads')
    next_follow_up = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        errors = {}
        if self.project_id and self.organization_id and self.project.organization_id != self.organization_id: errors['organization'] = 'Organization must match project.'
        if self.offplan_unit_id and self.project_id and self.offplan_unit.project_id != self.project_id: errors['offplan_unit'] = 'Unit must belong to project.'
        if self.buyer_id and self.organization_id and self.buyer.organization_id != self.organization_id: errors['buyer'] = 'Buyer must belong to organization.'
        if errors: raise ValidationError(errors)


class OffPlanReservation(models.Model):
    STATUS = [('pending','Pending'),('confirmed','Confirmed'),('converted','Converted to Sale'),('expired','Expired'),('cancelled','Cancelled')]
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='offplan_reservations')
    offplan_unit = models.ForeignKey('OffPlanUnit', on_delete=models.PROTECT, related_name='reservations')
    buyer = models.ForeignKey('OffPlanBuyer', on_delete=models.PROTECT, related_name='reservations')
    reservation_reference = models.CharField(max_length=100, unique=True)
    agreed_price = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    booking_amount_due = models.DecimalField(max_digits=16, decimal_places=2, default=MONEY_ZERO, validators=[MinValueValidator(MONEY_ZERO)])
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS, default='pending', db_index=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_offplan_reservations')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['offplan_unit'], condition=Q(status__in=['pending','confirmed']), name='offplan_one_active_reservation_per_unit')]

    def clean(self):
        errors = {}
        if self.offplan_unit_id and self.organization_id and self.offplan_unit.organization_id != self.organization_id: errors['offplan_unit'] = 'Unit belongs to another organization.'
        if self.buyer_id and self.organization_id and self.buyer.organization_id != self.organization_id: errors['buyer'] = 'Buyer belongs to another organization.'
        if self.expires_at and self._state.adding and self.expires_at <= timezone.now(): errors['expires_at'] = 'Expiry must be in the future.'
        if errors: raise ValidationError(errors)

    def __str__(self): return self.reservation_reference


class OffPlanSale(models.Model):
    STATUS = [('draft','Draft'),('contract_pending','Contract Pending'),('active','Active'),('paid','Fully Paid'),('completed','Completed'),('cancelled','Cancelled'),('defaulted','Defaulted')]
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='offplan_sales')
    offplan_unit = models.ForeignKey('OffPlanUnit', on_delete=models.PROTECT, related_name='sales')
    buyer = models.ForeignKey('OffPlanBuyer', on_delete=models.PROTECT, related_name='sales')
    reservation = models.OneToOneField('OffPlanReservation', null=True, blank=True, on_delete=models.PROTECT, related_name='sale')
    sale_reference = models.CharField(max_length=100, unique=True)
    sale_price = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=3, default='KES')
    deposit_required = models.DecimalField(max_digits=16, decimal_places=2, default=MONEY_ZERO, validators=[MinValueValidator(MONEY_ZERO)])
    contract_date = models.DateField(null=True, blank=True)
    agreement_url = models.URLField(blank=True)
    agreement_public_id = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS, default='draft', db_index=True)
    sales_agent = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='offplan_agent_sales')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='created_offplan_sales')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['offplan_unit'], condition=Q(status__in=['draft','contract_pending','active','paid','completed']), name='offplan_one_live_sale_per_unit')]

    def clean(self):
        errors = {}
        if self.offplan_unit_id and self.organization_id and self.offplan_unit.organization_id != self.organization_id: errors['offplan_unit'] = 'Unit belongs to another organization.'
        if self.buyer_id and self.organization_id and self.buyer.organization_id != self.organization_id: errors['buyer'] = 'Buyer belongs to another organization.'
        if self.reservation_id and self.offplan_unit_id and self.reservation.offplan_unit_id != self.offplan_unit_id: errors['reservation'] = 'Reservation is for another unit.'
        if self.reservation_id and self.buyer_id and self.reservation.buyer_id != self.buyer_id: errors['buyer'] = 'Buyer differs from reservation buyer.'
        if self.deposit_required is not None and self.sale_price is not None and self.deposit_required > self.sale_price: errors['deposit_required'] = 'Deposit cannot exceed sale price.'
        if errors: raise ValidationError(errors)

    @property
    def confirmed_total(self):
        from django.db.models import Sum
        return self.payments.filter(status='confirmed').aggregate(total=Sum('amount'))['total'] or MONEY_ZERO

    @property
    def outstanding_balance(self): return max(MONEY_ZERO, self.sale_price - self.confirmed_total)

    def __str__(self): return self.sale_reference


class OffPlanInstallment(models.Model):
    STATUS = [('pending','Pending'),('partially_paid','Partially Paid'),('paid','Paid'),('overdue','Overdue'),('waived','Waived')]
    sale = models.ForeignKey('OffPlanSale', on_delete=models.PROTECT, related_name='installments')
    installment_number = models.PositiveIntegerField()
    description = models.CharField(max_length=255, blank=True)
    due_date = models.DateField()
    amount_due = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['installment_number']
        constraints = [models.UniqueConstraint(fields=['sale','installment_number'], name='offplan_unique_sale_installment')]

    @property
    def amount_paid(self):
        from django.db.models import Sum
        return self.allocations.filter(payment__status='confirmed').aggregate(total=Sum('amount'))['total'] or MONEY_ZERO

    @property
    def balance(self): return max(MONEY_ZERO, self.amount_due - self.amount_paid)

    def __str__(self): return f'{self.sale.sale_reference} installment {self.installment_number}'


class OffPlanPayment(models.Model):
    STATUS = [('pending','Pending'),('confirmed','Confirmed'),('failed','Failed'),('reversed','Reversed')]
    METHODS = [('mpesa','M-Pesa'),('bank','Bank Transfer'),('card','Card'),('cash','Cash'),('other','Other')]
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, related_name='offplan_payments')
    sale = models.ForeignKey('OffPlanSale', on_delete=models.PROTECT, related_name='payments')
    payment_reference = models.CharField(max_length=150, unique=True)
    external_reference = models.CharField(max_length=150, blank=True)
    amount = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=3, default='KES')
    method = models.CharField(max_length=20, choices=METHODS)
    status = models.CharField(max_length=20, choices=STATUS, default='pending', db_index=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='recorded_offplan_payments')
    receipt_url = models.URLField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization','method','external_reference'], condition=~Q(external_reference=''), name='offplan_unique_external_payment_ref')]

    def clean(self):
        errors = {}
        if self.sale_id and self.organization_id and self.sale.organization_id != self.organization_id: errors['sale'] = 'Sale belongs to another organization.'
        if self.sale_id and self.currency != self.sale.currency: errors['currency'] = 'Currency must match sale currency.'
        if errors: raise ValidationError(errors)

    def __str__(self): return self.payment_reference


class OffPlanPaymentAllocation(models.Model):
    payment = models.ForeignKey('OffPlanPayment', on_delete=models.PROTECT, related_name='allocations')
    installment = models.ForeignKey('OffPlanInstallment', on_delete=models.PROTECT, related_name='allocations')
    amount = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['payment','installment'], name='offplan_unique_payment_installment_allocation')]

    def clean(self):
        if self.payment_id and self.installment_id and self.payment.sale_id != self.installment.sale_id:
            raise ValidationError({'installment': 'Payment and installment must belong to the same sale.'})


class OffPlanCommission(models.Model):
    STATUS = [('pending','Pending'),('approved','Approved'),('paid','Paid'),('cancelled','Cancelled')]
    sale = models.ForeignKey('OffPlanSale', on_delete=models.PROTECT, related_name='commissions')
    agent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='offplan_commissions')
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)])
    commission_amount = models.DecimalField(max_digits=16, decimal_places=2, validators=[MinValueValidator(MONEY_ZERO)])
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['sale','agent'], name='offplan_unique_sale_agent_commission')]


class OffPlanUnitHandover(models.Model):
    STATUS = [('pending','Pending'),('inspection','Buyer Inspection'),('ready','Ready'),('handed_over','Handed Over')]
    sale = models.OneToOneField('OffPlanSale', on_delete=models.PROTECT, related_name='unit_handover')
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    scheduled_date = models.DateField(null=True, blank=True)
    handed_over_at = models.DateTimeField(null=True, blank=True)
    buyer_accepted_at = models.DateTimeField(null=True, blank=True)
    keys_released = models.BooleanField(default=False)
    documents_released = models.BooleanField(default=False)
    buyer_notes = models.TextField(blank=True)
    manager_notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='recorded_offplan_handovers')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self): return f'Handover {self.sale.sale_reference}'





class KaskaziPaymentRequest(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending Approval"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("cancelled", "Cancelled"),
    ]

    # =====================================================
    # BOOKING
    # =====================================================

    booking = models.ForeignKey(
        KaskaziMaintenanceBooking,
        on_delete=models.PROTECT,
        related_name="payment_requests",
    )

    reference = models.UUIDField(
        null=True,
        blank=True,
        editable=False,
    )

    # =====================================================
    # APPROVAL USERS
    # =====================================================

    requested_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="kaskazi_payment_requests",
    )

    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="reviewed_kaskazi_payments",
        null=True,
        blank=True,
    )

    # =====================================================
    # WORKER SNAPSHOT
    # =====================================================

    external_worker_id = models.CharField(
        max_length=255,
    )

    worker_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    profession_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    experience_level = models.CharField(
        max_length=50,
        blank=True,
        default="",
    )

    experience_level_display = models.CharField(
        max_length=100,
        blank=True,
        default="",
    )

    # =====================================================
    # PLATFORM PRICING SNAPSHOT
    # =====================================================

    external_pricing_reference = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        db_index=True,
    )

    # Legacy compatibility.
    external_quote_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    pricing_period = models.CharField(
        max_length=20,
        choices=[
            ("day", "Daytime"),
            ("night", "Nighttime"),
        ],
        blank=True,
        default="",
    )

    base_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )

    night_surcharge = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ],
    )

    currency = models.CharField(
        max_length=10,
        default="KES",
    )

    pricing_snapshot = models.JSONField(
        default=dict,
        blank=True,
    )

    price_locked_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # =====================================================
    # APPROVAL STATUS
    # =====================================================

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="pending",
        db_index=True,
    )

    request_note = models.TextField(
        blank=True,
        default="",
    )

    review_note = models.TextField(
        blank=True,
        default="",
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:

        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["booking"],
                condition=models.Q(
                    status__in=[
                        "pending",
                        "approved",
                    ]
                ),
                name="unique_open_kaskazi_payment_request",
            )
        ]

    # =====================================================
    # PROPERTIES
    # =====================================================

    @property
    def organization(self):

        return self.booking.organization

    @property
    def is_approved(self):

        return self.status == "approved"

    @property
    def is_rejected(self):

        return self.status == "rejected"

    @property
    def is_pending(self):

        return self.status == "pending"

    @property
    def matches_booking_price(self):

        booking = self.booking

        return (
            booking.is_price_locked
            and bool(self.external_pricing_reference)
            and self.external_pricing_reference
            == booking.external_pricing_reference
            and self.external_worker_id
            == booking.external_worker_id
            and self.amount == booking.payable_amount
            and self.currency == booking.currency
            and self.price_locked_at
            == booking.price_locked_at
            and self.pricing_snapshot
            == booking.pricing_snapshot
        )

    @property
    def is_paid(self):

        return self.payments.filter(
            status="completed",
            verified_at__isnull=False,
            amount=self.amount,
            currency=self.currency,
        ).exists()

    # =====================================================
    # VALIDATION
    # =====================================================

    def clean(self):

        super().clean()

        if (
            self.reviewed_by_id
            and self.reviewed_by_id == self.requested_by_id
        ):

            raise ValidationError({
                "reviewed_by": (
                    "You cannot approve your own "
                    "payment request."
                )
            })

        if (
            self._state.adding
            and self.booking_id
            and not self.matches_booking_price
        ):

            raise ValidationError({
                "amount": (
                    "Payment request pricing does "
                    "not match the locked Kaskazi price."
                )
            })

    def __str__(self):

        return (
            f"Payment Request #{self.pk} - "
            f"{self.currency} {self.amount}"
        )






class KaskaziJobPayment(models.Model):

    STATUS_CHOICES = [
        ("initiated", "Initiated"),
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("cancelled", "Cancelled"),
        ("refunded", "Refunded"),
    ]

    payment_request = models.ForeignKey(
        KaskaziPaymentRequest,
        on_delete=models.PROTECT,
        related_name="payments",
    )

    initiated_by = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="initiated_kaskazi_payments",
    )

    reference = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    external_payment_id = models.CharField(
        max_length=255,
        unique=True,
        null=True,
        blank=True,
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ],
    )

    currency = models.CharField(
        max_length=10,
        default="KES",
    )

    payment_method = models.CharField(
        max_length=30,
        default="mpesa",
    )

    phone_number = models.CharField(
        max_length=30,
        blank=True,
        default="",
    )

    mpesa_receipt_number = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="initiated",
        db_index=True,
    )

    failure_reason = models.TextField(
        blank=True,
        default="",
    )

    paid_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    metadata = models.JSONField(
        default=dict,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["payment_request"],
                condition=models.Q(
                    status__in=[
                        "initiated",
                        "pending",
                        "completed",
                    ]
                ),
                name="unique_live_kaskazi_job_payment",
            ),
        ]

    @property
    def booking(self):
        return self.payment_request.booking

    @property
    def organization(self):
        return self.booking.organization

    @property
    def is_paid(self):
        return (
            self.status == "completed"
            and self.verified_at is not None
        )

    def __str__(self):
        return (
            f"{self.reference} - "
            f"{self.currency} {self.amount}"
        )




class KaskaziMaintenanceExpense(models.Model):

    payment = models.OneToOneField(
        KaskaziJobPayment,
        on_delete=models.PROTECT,
        related_name="maintenance_expense",
    )

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("0.01"))
        ],
    )

    currency = models.CharField(
        max_length=10,
        default="KES",
    )

    description = models.TextField(
        blank=True,
        default="",
    )

    expense_date = models.DateTimeField()

    refunded_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[
            MinValueValidator(Decimal("0.00"))
        ],
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-expense_date"]

    @property
    def booking(self):
        return self.payment.payment_request.booking

    @property
    def organization(self):
        return self.booking.organization

    @property
    def maintenance_ticket(self):
        return self.booking.maintenance_ticket

    @property
    def net_amount(self):
        return self.amount - self.refunded_amount

    def __str__(self):
        return (
            f"Maintenance Expense #{self.pk} - "
            f"{self.currency} {self.amount}"
        )


