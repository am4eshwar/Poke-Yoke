""" Student Onboarding Serializer """


from datetime import date, timedelta

from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .dcyn import student_onboarding_validator
from .models import StudentOnboarding


class StudentOnboardingSerializer(serializers.ModelSerializer):
    """ Serializer for student onboarding records. """

    # Explicit Field Declarations

    student_id = serializers.CharField(
        min_length=9,
        max_length=9,
        validators=[
            RegexValidator(
                regex=r"^STU-\d{5}$",
                message="Student ID must match format STU-XXXXX (e.g., STU-00001).",
            ),
            UniqueValidator(queryset=StudentOnboarding.objects.all()),
        ],
        help_text="Unique student identifier (format: STU-XXXXX)",
    )

    full_name = serializers.CharField(
        min_length=2,
        max_length=200,
        help_text="Student full legal name (2–200 characters)",
    )

    email = serializers.EmailField(
        max_length=254,
        validators=[UniqueValidator(queryset=StudentOnboarding.objects.all())],
        help_text="Valid email address",
    )

    department = serializers.ChoiceField(
        choices=StudentOnboarding.Department.choices,
        help_text="Academic department code",
    )

    enrollment_date = serializers.DateField(
        help_text="Enrollment date (ISO 8601: YYYY-MM-DD)",
    )

    gpa = serializers.FloatField(
        required=False,
        allow_null=True,
        validators=[
            MinValueValidator(0.0),
            MaxValueValidator(4.0),
        ],
        help_text="Grade point average (0.00 – 4.00)",
    )

    phone = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=16,
        validators=[
            RegexValidator(
                regex=r"^\+[1-9]\d{6,14}$",
                message="Phone must be in E.164 format (e.g., +14155552671).",
            ),
        ],
        help_text="Contact phone in E.164 format",
    )

    address = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=500,
        help_text="Mailing address (max 500 characters)",
    )

    consent_data_processing = serializers.BooleanField(
        help_text="Data processing consent (MUST be true)",
    )

    consent_communications = serializers.BooleanField(
        help_text="Communications consent",
    )

    region = serializers.ChoiceField(
        choices=StudentOnboarding.Region.choices,
        help_text="Geographic region (APAC, EMEA, AMER)",
    )

    status = serializers.ChoiceField(
        choices=StudentOnboarding.Status.choices,
        default=StudentOnboarding.Status.ACTIVE,
        help_text="Enrollment status",
    )

    class Meta:
        model = StudentOnboarding
        fields = [
            "id",
            "student_id",
            "full_name",
            "email",
            "department",
            "enrollment_date",
            "gpa",
            "phone",
            "address",
            "consent_data_processing",
            "consent_communications",
            "region",
            "status",
            "ingested_at",
        ]
        read_only_fields = ["id", "ingested_at"]

    # Field-Level Validators

    def validate_student_id(self, value: str) -> str:
        """ DCYN Check: Student ID must be exactly STU-XXXXX format. """
        # RegexValidator handles format; this catches edge cases
        if not value.startswith("STU-"):
            raise serializers.ValidationError(
                "Student ID must start with 'STU-' prefix."
            )
        return value.upper()

    def validate_full_name(self, value: str) -> str:
        """ DCYN Check: Name must contain only valid characters. """
        # Strip excessive whitespace
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise serializers.ValidationError(
                "Full name must be at least 2 characters after trimming whitespace."
            )
        return cleaned

    def validate_email(self, value: str) -> str:
        """ DCYN Check: Email must be lowercase and valid format. """
        return value.lower().strip()

    def validate_enrollment_date(self, value: date) -> date:
        """ DCYN Check: Enrollment date must be within valid range. """
        today = timezone.now().date()
        max_future = today + timedelta(days=365)
        min_past = today - timedelta(days=365 * 50)

        if value > max_future:
            raise serializers.ValidationError(
                f"Enrollment date cannot be more than 1 year in the future "
                f"(max: {max_future.isoformat()})."
            )
        if value < min_past:
            raise serializers.ValidationError(
                f"Enrollment date cannot be more than 50 years in the past "
                f"(min: {min_past.isoformat()})."
            )
        return value

    def validate_gpa(self, value: float | None) -> float | None:
        """ DCYN Check: GPA must be between 0.00 and 4.00. """
        if value is None:
            return value
        # Round to 2 decimal places for consistency
        return round(value, 2)

    def validate_consent_data_processing(self, value: bool) -> bool:
        """ DCYN Check: Data processing consent MUST be True. """
        if value is not True:
            raise serializers.ValidationError(
                "Data processing consent is required. "
                "Cannot onboard a student without explicit consent."
            )
        return value

    def validate_phone(self, value: str | None) -> str | None:
        """ DCYN Check: Phone must be E.164 or empty. """
        if not value or value.strip() == "":
            return None
        return value.strip()

    def validate_address(self, value: str | None) -> str | None:
        """ DCYN Check: Address is optional but bounded to 500 chars. """
        if not value or value.strip() == "":
            return None
        return value.strip()

    # Object-Level Validation

    def validate(self, attrs: dict) -> dict:
        """ Run cross-field validation and DCYN binary checks. """
        # Build a raw payload dict for DCYN (using string values
        dcyn_payload = {}
        for field_name in student_onboarding_validator.field_names:
            if field_name in attrs:
                value = attrs[field_name]
                # Convert date objects back to strings for DCYN format check
                if isinstance(value, date):
                    dcyn_payload[field_name] = value.isoformat()
                else:
                    dcyn_payload[field_name] = value
            elif field_name in (self.initial_data or {}):
                dcyn_payload[field_name] = self.initial_data[field_name]

        # Run DCYN validation
        dcyn_errors = student_onboarding_validator.get_errors(dcyn_payload)
        if dcyn_errors:
            # Convert DCYN errors to DRF format
            drf_errors = {}
            for field_name, error_msgs in dcyn_errors.items():
                drf_errors[field_name] = [
                    msg.split(": ", 1)[-1] if ": " in msg else msg
                    for msg in error_msgs
                ]
            raise serializers.ValidationError(drf_errors)

        # Cross-field check: if status is GRADUATED, GPA should be present
        if attrs.get("status") == "GRADUATED" and attrs.get("gpa") is None:
            raise serializers.ValidationError({
                "gpa": "GPA is required for students with GRADUATED status.",
            })

        return attrs

    # DCYN Report (for debugging and audit trails)

    def get_dcyn_report(self, data: dict) -> dict:
        """ Generate a full DCYN validation report for the given data. """
        return student_onboarding_validator.get_full_report(data)
