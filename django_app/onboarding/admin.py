""" Admin registration for Student Onboarding model. """


from django.contrib import admin

from .models import StudentOnboarding


@admin.register(StudentOnboarding)
class StudentOnboardingAdmin(admin.ModelAdmin):
    """ Admin interface for student onboarding records. """

    list_display = [
        "student_id",
        "full_name",
        "email",
        "department",
        "region",
        "status",
        "ingested_at",
    ]
    list_filter = ["department", "region", "status"]
    search_fields = ["student_id", "full_name", "email"]
    readonly_fields = ["ingested_at"]
    ordering = ["-ingested_at"]
