""" Onboarding app URL configuration. """


from django.urls import path

from . import views

app_name = "onboarding"

urlpatterns = [
    # CRUD endpoints
    path(
        "onboard/",
        views.StudentOnboardingListCreate.as_view(),
        name="onboard-list-create",
    ),
    path(
        "onboard/<int:pk>/",
        views.StudentOnboardingDetail.as_view(),
        name="onboard-detail",
    ),
    # DCYN validation (no save)
    path(
        "onboard/validate/",
        views.dcyn_validate,
        name="dcyn-validate",
    ),
    # DCYN schema introspection
    path(
        "onboard/schema/",
        views.dcyn_schema,
        name="dcyn-schema",
    ),
]
