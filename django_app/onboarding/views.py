""" Student Onboarding API Views """


from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .dcyn import student_onboarding_validator
from .models import StudentOnboarding
from .serializers import StudentOnboardingSerializer


class StudentOnboardingListCreate(generics.ListCreateAPIView):
    """ List all onboarding records or create a new one. """

    queryset = StudentOnboarding.objects.all()
    serializer_class = StudentOnboardingSerializer


class StudentOnboardingDetail(generics.RetrieveUpdateDestroyAPIView):
    """ Retrieve, update, or delete a specific onboarding record. """

    queryset = StudentOnboarding.objects.all()
    serializer_class = StudentOnboardingSerializer


@api_view(["POST"])
def dcyn_validate(request):
    """ Run DCYN validation without saving to the database. """
    report = student_onboarding_validator.get_full_report(request.data)
    return Response(report, status=status.HTTP_200_OK)


@api_view(["GET"])
def dcyn_schema(request):
    """ Return the DCYN field specification schema. """
    from .dcyn import STUDENT_ONBOARDING_SPECS

    fields = []
    for spec in STUDENT_ONBOARDING_SPECS:
        field_info = {
            "name": spec.name,
            "required": spec.required,
            "type": (
                spec.field_type.__name__
                if isinstance(spec.field_type, type)
                else " | ".join(t.__name__ for t in spec.field_type)
            ),
        }
        if spec.pattern:
            field_info["pattern"] = spec.pattern
        if spec.min_length is not None:
            field_info["min_length"] = spec.min_length
        if spec.max_length is not None:
            field_info["max_length"] = spec.max_length
        if spec.min_value is not None:
            field_info["min_value"] = spec.min_value
        if spec.max_value is not None:
            field_info["max_value"] = spec.max_value
        if spec.choices is not None:
            field_info["choices"] = list(spec.choices)
        fields.append(field_info)

    return Response({"fields": fields}, status=status.HTTP_200_OK)
