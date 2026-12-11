import hashlib
import secrets

from django.conf import settings
from django.core.validators import validate_email
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone
from django.contrib.postgres.fields import ArrayField


# Placeholder for institutions whose email isn't known yet (migrated data).
UNKNOWN_EMAIL = "Unknown"

def validate_email_or_unknown(value):
    """A real email address, or exactly UNKNOWN_EMAIL."""
    if value != UNKNOWN_EMAIL:
        validate_email(value)


class Institution(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=150)
    department = models.CharField(max_length=150, blank=True)
    contact = models.CharField(max_length=120)
    address = models.CharField(max_length=200)
    phone_number = models.CharField(max_length=10)
    email = models.CharField(max_length=100, validators=[validate_email_or_unknown])
    class Meta:
        # Ensure no duplicate combinations of name and contact
        unique_together = ['name', 'contact']

    def __str__(self):
        return f"{self.name}"
    
class Instrument(models.Model):
    id = models.CharField(primary_key=True,max_length=50)
    instrument_type = models.CharField(max_length=75)
    make = models.CharField(max_length=50)
    notes = models.TextField(max_length=300, blank=True)
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE)
    def __str__(self):
        return f"{self.instrument_type} {self.id}"

class Pipette(Instrument):
    pipette_type = models.CharField(max_length=100)
    volume = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.id} {self.volume}"

class RPM(Instrument):
    rpm_type = models.CharField(max_length=100)
    rpm_model = models.CharField(max_length=50, blank=True, default="N/A")
    rpm_test = ArrayField(
        models.IntegerField(
            error_messages={
                'invalid': 'Please enter a valid whole number for each RPM Test value.'
            }
        ),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    rpm_actual = ArrayField(
        models.IntegerField(
            error_messages={
                'invalid': 'Please enter a valid whole number for each RPM Actual value.'
            }
        ),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    timer_test = ArrayField(
        models.DurationField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    timer_actual = ArrayField(
        models.DurationField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    def __str__(self):
        return f"{self.id} {self.rpm_test} {self.rpm_actual}"
    def save(self, *args, **kwargs):
        if not self.rpm_model.strip():  # Replace empty or whitespace-only values
            self.rpm_model = "N/A"
        super().save(*args, **kwargs)

class Temperature(Instrument):
    temperature_type = models.CharField(max_length=100)
    temperature_model = models.CharField(max_length=50, blank=True, default="N/A")
    temperature_test = ArrayField(
        models.DecimalField(max_digits=6, decimal_places=3),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    temperature_actual = ArrayField(
        models.DecimalField(max_digits=6, decimal_places=3),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    humidity_test = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    humidity_actual = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    def __str__(self):
        return f"{self.id} {self.temperature_type} {self.temperature_test} {self.temperature_actual}"
    def save(self, *args, **kwargs):
        if not self.temperature_model.strip():  # Replace empty or whitespace-only values
            self.temperature_model = "N/A"
        super().save(*args, **kwargs)
    
class Microscope(Instrument):
    microscope_type = models.CharField(max_length=100)
    microscope_model = models.CharField(max_length=50, blank=True, default="N/A")
    def save(self, *args, **kwargs):
        if not self.microscope_model.strip():  # Replace empty or whitespace-only values
            self.microscope_model = "N/A"
        super().save(*args, **kwargs)

class Timer(Instrument):
    timer_type = models.CharField(max_length=100)
    timer_model = models.CharField(max_length=50, blank=True, default="N/A")
    timer_test = ArrayField(
        models.DurationField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    timer_actual = ArrayField(
        models.DurationField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    def save(self, *args, **kwargs):
        if not self.timer_model.strip():  # Replace empty or whitespace-only values
            self.timer_model = "N/A"
        super().save(*args, **kwargs)

class ThermoRPM(Instrument):
    thermoRPM_type = models.CharField(max_length=100)
    thermoRPM_model = models.CharField(max_length=50, blank=True, default="N/A")
    rpm_test = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    rpm_actual = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    temperature_test = ArrayField(
        models.DecimalField(max_digits=6, decimal_places=3),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    temperature_actual = ArrayField(
        models.DecimalField(max_digits=6, decimal_places=3),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    timer_test = ArrayField(
        models.DurationField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    timer_actual = ArrayField(
        models.DurationField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    def save(self, *args, **kwargs):
        if not self.thermoRPM_model.strip():  # Replace empty or whitespace-only values
            self.thermoRPM_model = "N/A"
        super().save(*args, **kwargs)

class Balance(Instrument):
    balance_type = models.CharField(max_length=100)
    balance_model = models.CharField(max_length=50, blank=True, default="N/A")
    unit_type = models.CharField(max_length=10)
    weight_test = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    weight_actual = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    def save(self, *args, **kwargs):
        if not self.balance_model.strip():  # Replace empty or whitespace-only values
            self.balance_model = "N/A"
        super().save(*args, **kwargs)

class PHMeter(Instrument):
    pH_meter_model = models.CharField(max_length=50, blank=True, default="N/A")
    pH4_test = models.IntegerField(null=True, blank=True)
    pH4_actual = models.IntegerField(null=True, blank=True)
    pH7_test = models.IntegerField(null=True, blank=True)
    pH7_actual = models.IntegerField(null=True, blank=True)
    pH10_test = models.IntegerField(null=True, blank=True)
    pH10_actual = models.IntegerField(null=True, blank=True)
    def save(self, *args, **kwargs):
        if not self.pH_meter_model.strip():  # Replace empty or whitespace-only values
            self.pH_meter_model = "N/A"
        super().save(*args, **kwargs)

class Airflow(Instrument):
    airflow_type = models.CharField(max_length=100)
    airflow_model = models.CharField(max_length=50, blank=True, default="N/A")
    downflow = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    inflow = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    uv_light_test = models.CharField(max_length=10, blank=True)
    filter_leak_test = models.CharField(max_length=10, blank=True)
    pcr_airflow = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    particle_size = ArrayField(
        models.IntegerField(),
        blank=True,   # Allows the field to be blank in forms
        default=list  # Ensures an empty list is used if no value is provided
    )
    def save(self, *args, **kwargs):
        if not self.airflow_model.strip():  # Replace empty or whitespace-only values
            self.airflow_model = "N/A"
        super().save(*args, **kwargs)


class Refrigeration(Instrument):
    refrigeration_type = models.CharField(max_length=100)
    refrigeration_model = models.CharField(max_length=50, blank=True, default="N/A")
    voltage = models.DecimalField(max_digits=6, decimal_places=1, null=True, blank=True)
    temperature1_test = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    temperature1_actual = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    temperature2_test = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    temperature2_actual = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    def save(self, *args, **kwargs):
        if not self.refrigeration_model.strip():  # Replace empty or whitespace-only values
            self.refrigeration_model = "N/A"
        super().save(*args, **kwargs)

# Instruments that don't fit the other types and/or have no measured values
# (e.g. electrical-safety-only analyzers).
class Other(Instrument):
    other_type = models.CharField(max_length=100)
    other_model = models.CharField(max_length=50, blank=True, default="N/A")
    def save(self, *args, **kwargs):
        if not self.other_model.strip():  # Replace empty or whitespace-only values
            self.other_model = "N/A"
        super().save(*args, **kwargs)


class Service_Order(models.Model):
    so_number = models.AutoField(primary_key=True)
    date = models.DateField(auto_now_add=True)
    institution = models.ForeignKey(Institution, on_delete=models.CASCADE)
    instrument_list = ArrayField(models.CharField(max_length=50))
    additional_contact = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f"{self.so_number} {self.date} {self.institution}"


# --- Dropdown options --------------------------------------------------------
# Fixed lists. They are tied to code (each instrument type has its own model and
# form, and unit/evaluation values drive calculations), so they live here, not in
# the database, and can't be added to from the app.
INSTRUMENT_TYPES = ["Pipette", "RPM", "Temperature", "Microscope", "Timer", "ThermoRPM",
                    "Balance", "pH Meter", "Airflow", "Refrigeration", "Other"]
UNIT_TYPES = ["g", "kg", "lb"]
EVALUATION_TYPES = ["PASS", "FAIL"]


class DropdownOption(models.Model):
    """One choice in an instrument subtype dropdown (Pipette Type, RPM Type, ...).

    Stored in the database so options added with the + button survive deploys and
    are shared by every Cloud Run instance. Templates get them via
    vitec.utils.dropdown_context().
    """

    class ListKey(models.TextChoices):
        # value = the template variable / data-dropdown-key of the dropdown
        PIPETTE = "pipette_types", "Pipette Type"
        RPM = "rpm_types", "RPM Type"
        TEMPERATURE = "temperature_types", "Temperature Type"
        MICROSCOPE = "microscope_types", "Microscope Type"
        TIMER = "timer_types", "Timer Type"
        THERMO_RPM = "thermoRPM_types", "ThermoRPM Type"
        BALANCE = "balance_types", "Balance Type"
        AIRFLOW = "airflow_types", "Airflow Type"
        REFRIGERATION = "refrigeration_types", "Refrigeration Type"
        OTHER = "other_types", "Other Type"

    list_key = models.CharField("dropdown", max_length=30, choices=ListKey.choices)
    # Same max_length as the instrument subtype fields the value is saved into.
    value = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["list_key", "id"]  # options show in the order they were added
        constraints = [
            models.UniqueConstraint(
                Lower("value"), "list_key", name="unique_dropdown_option_per_list",
                violation_error_message="That option is already in this dropdown.",
            ),
        ]

    def __str__(self):
        return f"{self.get_list_key_display()}: {self.value}"

    def clean_fields(self, exclude=None):
        # Trim and collapse whitespace so "Hot  Plate " and "Hot Plate" are the same
        # option. Done before field validation so an all-spaces value counts as blank.
        self.value = " ".join((self.value or "").split())
        super().clean_fields(exclude=exclude)

    def usage_count(self):
        """How many instruments currently use this option."""
        model, field = SUBTYPE_FIELDS[self.list_key]
        return model.objects.filter(**{f"{field}__iexact": self.value}).count()


# instrument_type -> the model, its subtype dropdown and the field the subtype is saved in.
# pH Meter has no subtype.
INSTRUMENT_MODELS = {
    "Pipette": Pipette, "RPM": RPM, "Temperature": Temperature, "Microscope": Microscope,
    "Timer": Timer, "ThermoRPM": ThermoRPM, "Balance": Balance, "pH Meter": PHMeter,
    "Airflow": Airflow, "Refrigeration": Refrigeration, "Other": Other,
}
SUBTYPE_LISTS = {
    "Pipette": (DropdownOption.ListKey.PIPETTE, "pipette_type"),
    "RPM": (DropdownOption.ListKey.RPM, "rpm_type"),
    "Temperature": (DropdownOption.ListKey.TEMPERATURE, "temperature_type"),
    "Microscope": (DropdownOption.ListKey.MICROSCOPE, "microscope_type"),
    "Timer": (DropdownOption.ListKey.TIMER, "timer_type"),
    "ThermoRPM": (DropdownOption.ListKey.THERMO_RPM, "thermoRPM_type"),
    "Balance": (DropdownOption.ListKey.BALANCE, "balance_type"),
    "Airflow": (DropdownOption.ListKey.AIRFLOW, "airflow_type"),
    "Refrigeration": (DropdownOption.ListKey.REFRIGERATION, "refrigeration_type"),
    "Other": (DropdownOption.ListKey.OTHER, "other_type"),
}
# list_key -> (model, field), e.g. "rpm_types" -> (RPM, "rpm_type")
SUBTYPE_FIELDS = {key: (INSTRUMENT_MODELS[itype], field) for itype, (key, field) in SUBTYPE_LISTS.items()}


# --- Label listener tokens ---------------------------------------------------
class LabelToken(models.Model):
    """API token for the Zebra label listener on one computer (see label_listener/README.md).

    The listener sends it as "Authorization: Bearer <token>" to the label_data view,
    so it never needs a user's password. Only a SHA-256 hash is stored; the token
    itself is shown once, when it is created in the admin. Untick is_active to
    revoke it (e.g. a lost laptop).
    """
    name = models.CharField(max_length=100, help_text="Which computer uses it, e.g. \"Front desk laptop\".")
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    is_active = models.BooleanField("active", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                   on_delete=models.SET_NULL, related_name="+")
    last_used_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @staticmethod
    def hash_token(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def set_new_token(self):
        """Give this record a fresh random token; returns the token (only time it's visible)."""
        token = secrets.token_urlsafe(32)
        self.token_hash = self.hash_token(token)
        return token

    @classmethod
    def from_request(cls, request):
        """The active token in the request's Authorization header, or None."""
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            return None
        label_token = cls.objects.filter(token_hash=cls.hash_token(token.strip()), is_active=True).first()
        if label_token:
            cls.objects.filter(pk=label_token.pk).update(last_used_at=timezone.now())
        return label_token

