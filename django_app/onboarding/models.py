""" Student Onboarding Model """


from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models


class StudentOnboarding(models.Model):
    """ Student onboarding record. """

    # Choice Constants (shared with serializer and DCYN)

    class Region(models.TextChoices):
        """ Geographic regions — must match RLS policy in main.tf. """

        APAC = "APAC", "Asia-Pacific"
        EMEA = "EMEA", "Europe, Middle East & Africa"
        AMER = "AMER", "Americas"

    class Status(models.TextChoices):
        """ Enrollment status values. """

        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        GRADUATED = "GRADUATED", "Graduated"
        SUSPENDED = "SUSPENDED", "Suspended"

    class Department(models.TextChoices):
        """ Academic department codes. """

        CS = "CS", "Computer Science"
        EE = "EE", "Electrical Engineering"
        ME = "ME", "Mechanical Engineering"
        CE = "CE", "Civil Engineering"
        BIO = "BIO", "Biology"
        CHEM = "CHEM", "Chemistry"
        PHYS = "PHYS", "Physics"
        MATH = "MATH", "Mathematics"
        BUS = "BUS", "Business Administration"
        LAW = "LAW", "Law"

    # Fields — 13 columns matching BigQuery schema exactly

    # 1. student_id: STRING, REQUIRED, unique, format STU-XXXXX
    student_id = models.CharField(
        max_length=9,
        unique=True,
        help_text="Unique student identifier (format: STU-XXXXX)",
        validators=[
            RegexValidator(
                regex=r"^STU-\d{5}$",
                message="Student ID must match format STU-XXXXX (e.g., STU-00001)",
            ),
            MinLengthValidator(9),
        ],
    )

    # 2. full_name: STRING, REQUIRED
    full_name = models.CharField(
        max_length=200,
        help_text="Student full legal name",
        validators=[MinLengthValidator(2)],
    )

    # 3. email: STRING, REQUIRED, unique, email format
    email = models.EmailField(
        unique=True,
        max_length=254,
        help_text="Student email address (validated format)",
    )

    # 4. department: STRING, REQUIRED, enumerated
    department = models.CharField(
        max_length=4,
        choices=Department.choices,
        help_text="Academic department code",
    )

    # 5. enrollment_date: DATE, REQUIRED
    enrollment_date = models.DateField(
        help_text="Date of enrollment (ISO 8601: YYYY-MM-DD)",
    )

    # 6. gpa: FLOAT64, NULLABLE, range 0.00–4.00
    gpa = models.FloatField(
        null=True,
        blank=True,
        help_text="Grade point average (0.00 – 4.00)",
        validators=[
            MinValueValidator(0.0),
            MaxValueValidator(4.0),
        ],
    )

    # 7. phone: STRING, NULLABLE, E.164 format
    phone = models.CharField(
        max_length=16,
        null=True,
        blank=True,
        help_text="Contact phone number (E.164 format: +1234567890)",
        validators=[
            RegexValidator(
                regex=r"^\+[1-9]\d{6,14}$",
                message="Phone must be in E.164 format (e.g., +14155552671)",
            ),
        ],
    )

    # 8. address: STRING, NULLABLE
    address = models.TextField(
        null=True,
        blank=True,
        max_length=500,
        help_text="Mailing address",
        validators=[MaxLengthValidator(500)],
    )

    # 9. consent_data_processing: BOOLEAN, REQUIRED
    consent_data_processing = models.BooleanField(
        help_text="DCYN: Student consented to data processing (must be True)",
    )

    # 10. consent_communications: BOOLEAN, REQUIRED
    consent_communications = models.BooleanField(
        help_text="DCYN: Student consented to receiving communications",
    )

    # 11. region: STRING, REQUIRED, enumerated (matches RLS filter)
    region = models.CharField(
        max_length=4,
        choices=Region.choices,
        help_text="Geographic region (APAC, EMEA, AMER) — used as RLS filter in BigQuery",
    )

    # 12. status: STRING, REQUIRED, enumerated, defaults to ACTIVE
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
        help_text="Enrollment status (ACTIVE, INACTIVE, GRADUATED, SUSPENDED)",
    )

    # 13. ingested_at: TIMESTAMP, REQUIRED, auto-generated
    ingested_at = models.DateTimeField(
        auto_now_add=True,
        help_text="UTC timestamp of data ingestion (auto-generated)",
    )

    # Meta

    class Meta:
        db_table = "student_onboarding"
        ordering = ["-ingested_at"]
        verbose_name = "Student Onboarding Record"
        verbose_name_plural = "Student Onboarding Records"
        indexes = [
            models.Index(fields=["student_id"], name="idx_student_id"),
            models.Index(fields=["email"], name="idx_email"),
            models.Index(fields=["region"], name="idx_region"),
            models.Index(fields=["department"], name="idx_department"),
            models.Index(fields=["status"], name="idx_status"),
        ]

    # String Representation

    def __str__(self):
        return f"{self.student_id} — {self.full_name} ({self.department})"
