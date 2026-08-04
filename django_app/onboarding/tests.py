""" Student Onboarding Tests """


from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .dcyn import (
    DCYNFieldSpec,
    DCYNValidator,
    student_onboarding_validator,
)
from .serializers import StudentOnboardingSerializer

# Valid Payload Factory

def _valid_payload(**overrides) -> dict:
    """ Return a complete valid payload with optional overrides. """
    base = {
        "student_id": "STU-12345",
        "full_name": "Jane Doe",
        "email": "jane.doe@university.edu",
        "department": "CS",
        "enrollment_date": "2025-09-01",
        "gpa": 3.85,
        "phone": "+14155552671",
        "address": "123 University Ave, Building A",
        "consent_data_processing": True,
        "consent_communications": True,
        "region": "APAC",
        "status": "ACTIVE",
    }
    base.update(overrides)
    return base


# 1. DCYN Library Unit Tests

class TestDCYNFieldSpec(TestCase):
    """ Test individual DCYNFieldSpec validation rules. """

    # PRESENT checks

    def test_required_field_present(self):
        """ YES: Required field with a value passes PRESENT check. """
        spec = DCYNFieldSpec(name="test", required=True, field_type=str)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "hello")
        self.assertTrue(result.passed)
        self.assertEqual(result.checks[0].name, "PRESENT")
        self.assertTrue(result.checks[0].passed)

    def test_required_field_missing(self):
        """ NO: Required field with None fails PRESENT check. """
        spec = DCYNFieldSpec(name="test", required=True, field_type=str)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, None)
        self.assertFalse(result.passed)
        self.assertEqual(result.checks[0].verdict, "NO")

    def test_required_field_empty_string(self):
        """ NO: Required field with empty string fails PRESENT check. """
        spec = DCYNFieldSpec(name="test", required=True, field_type=str)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "")
        self.assertFalse(result.passed)

    def test_optional_field_missing(self):
        """ YES: Optional field with None passes (skips remaining checks). """
        spec = DCYNFieldSpec(name="test", required=False, field_type=str)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, None)
        self.assertTrue(result.passed)

    # TYPE checks

    def test_correct_type(self):
        """ YES: Value matches expected type. """
        spec = DCYNFieldSpec(name="test", field_type=str)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "hello")
        type_check = [c for c in result.checks if c.name == "TYPE"]
        self.assertTrue(type_check[0].passed)

    def test_wrong_type(self):
        """ NO: Value does not match expected type. """
        spec = DCYNFieldSpec(name="test", field_type=str)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, 12345)
        self.assertFalse(result.passed)

    def test_bool_not_accepted_as_numeric(self):
        """ NO: Boolean should not pass as int/float (Python quirk). """
        spec = DCYNFieldSpec(name="test", field_type=(int, float))
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, True)
        self.assertFalse(result.passed)

    def test_numeric_types(self):
        """ YES: int and float both accepted when field_type=(int, float). """
        spec = DCYNFieldSpec(name="test", required=False, field_type=(int, float))
        validator = DCYNValidator([spec])
        self.assertTrue(validator.validate_field(spec, 3).passed)
        self.assertTrue(validator.validate_field(spec, 3.5).passed)

    # FORMAT checks

    def test_valid_pattern(self):
        """ YES: Value matches regex pattern. """
        spec = DCYNFieldSpec(name="test", pattern=r"^STU-\d{5}$")
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "STU-12345")
        self.assertTrue(result.passed)

    def test_invalid_pattern(self):
        """ NO: Value does not match regex pattern. """
        spec = DCYNFieldSpec(name="test", pattern=r"^STU-\d{5}$")
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "STUDENT-1")
        self.assertFalse(result.passed)
        format_check = [c for c in result.checks if c.name == "FORMAT"]
        self.assertEqual(format_check[0].verdict, "NO")

    # RANGE checks

    def test_string_length_in_range(self):
        """ YES: String length within min/max bounds. """
        spec = DCYNFieldSpec(name="test", min_length=2, max_length=10)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "hello")
        self.assertTrue(result.passed)

    def test_string_too_short(self):
        """ NO: String shorter than min_length. """
        spec = DCYNFieldSpec(name="test", min_length=5)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "hi")
        self.assertFalse(result.passed)

    def test_string_too_long(self):
        """ NO: String longer than max_length. """
        spec = DCYNFieldSpec(name="test", max_length=5)
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "hello world")
        self.assertFalse(result.passed)

    def test_numeric_value_in_range(self):
        """ YES: Numeric value within min/max bounds. """
        spec = DCYNFieldSpec(
            name="test", required=False, field_type=(int, float),
            min_value=0.0, max_value=4.0,
        )
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, 3.5)
        self.assertTrue(result.passed)

    def test_numeric_value_below_min(self):
        """ NO: Numeric value below minimum. """
        spec = DCYNFieldSpec(
            name="test", field_type=(int, float), min_value=0.0,
        )
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, -1.0)
        self.assertFalse(result.passed)

    def test_numeric_value_above_max(self):
        """ NO: Numeric value above maximum. """
        spec = DCYNFieldSpec(
            name="test", field_type=(int, float), max_value=4.0,
        )
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, 5.0)
        self.assertFalse(result.passed)

    # ALLOWED checks

    def test_value_in_choices(self):
        """ YES: Value is in the allowed set. """
        spec = DCYNFieldSpec(name="test", choices=("A", "B", "C"))
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "B")
        self.assertTrue(result.passed)

    def test_value_not_in_choices(self):
        """ NO: Value is not in the allowed set. """
        spec = DCYNFieldSpec(name="test", choices=("A", "B", "C"))
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, "D")
        self.assertFalse(result.passed)

    # CUSTOM checks

    def test_custom_check_passes(self):
        """ YES: Custom predicate returns True. """
        spec = DCYNFieldSpec(
            name="test", field_type=bool,
            custom_check=lambda v: v is True,
            custom_check_name="MUST_BE_TRUE",
        )
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, True)
        self.assertTrue(result.passed)

    def test_custom_check_fails(self):
        """ NO: Custom predicate returns False. """
        spec = DCYNFieldSpec(
            name="test", field_type=bool,
            custom_check=lambda v: v is True,
            custom_check_name="MUST_BE_TRUE",
        )
        validator = DCYNValidator([spec])
        result = validator.validate_field(spec, False)
        self.assertFalse(result.passed)


class TestDCYNStudentOnboarding(TestCase):
    """ Test the pre-configured student onboarding validator. """

    def test_valid_payload_passes(self):
        """ YES: Complete valid payload passes all DCYN checks. """
        payload = _valid_payload()
        self.assertTrue(student_onboarding_validator.is_valid(payload))

    def test_missing_required_field_fails(self):
        """ NO: Missing student_id fails validation. """
        payload = _valid_payload()
        del payload["student_id"]
        self.assertFalse(student_onboarding_validator.is_valid(payload))

    def test_invalid_student_id_format(self):
        """ NO: student_id not matching STU-XXXXX fails FORMAT check. """
        payload = _valid_payload(student_id="INVALID")
        result = student_onboarding_validator.validate_payload(payload)
        self.assertFalse(result["student_id"].passed)

    def test_invalid_region(self):
        """ NO: region not in (APAC, EMEA, AMER) fails ALLOWED check. """
        payload = _valid_payload(region="UNKNOWN")
        result = student_onboarding_validator.validate_payload(payload)
        self.assertFalse(result["region"].passed)

    def test_gpa_out_of_range(self):
        """ NO: GPA above 4.0 fails RANGE check. """
        payload = _valid_payload(gpa=5.0)
        result = student_onboarding_validator.validate_payload(payload)
        self.assertFalse(result["gpa"].passed)

    def test_consent_false_fails(self):
        """ NO: consent_data_processing = False fails CUSTOM check. """
        payload = _valid_payload(consent_data_processing=False)
        result = student_onboarding_validator.validate_payload(payload)
        self.assertFalse(result["consent_data_processing"].passed)

    def test_optional_field_absent(self):
        """ YES: Optional gpa field absent is acceptable. """
        payload = _valid_payload()
        del payload["gpa"]
        result = student_onboarding_validator.validate_payload(payload)
        self.assertTrue(result["gpa"].passed)

    def test_full_report_structure(self):
        """ Report contains expected keys and field count. """
        payload = _valid_payload()
        report = student_onboarding_validator.get_full_report(payload)
        self.assertIn("valid", report)
        self.assertIn("total_fields", report)
        self.assertIn("fields", report)
        self.assertEqual(report["total_fields"], 12)  # 12 specs (ingested_at excluded)

    def test_error_messages_format(self):
        """ Error messages are human-readable strings. """
        payload = _valid_payload(student_id="BAD")
        errors = student_onboarding_validator.get_errors(payload)
        self.assertIn("student_id", errors)
        self.assertIsInstance(errors["student_id"], list)
        self.assertTrue(len(errors["student_id"]) > 0)


# 2. DRF Serializer Validation Tests

class TestStudentOnboardingSerializer(TestCase):
    """ Test the DRF serializer with exact field validation. """

    def test_valid_payload_creates_record(self):
        """ Valid payload passes serializer and creates a DB record. """
        serializer = StudentOnboardingSerializer(data=_valid_payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        record = serializer.save()
        self.assertEqual(record.student_id, "STU-12345")
        self.assertIsNotNone(record.ingested_at)

    def test_missing_student_id_rejected(self):
        """ Missing required field returns 400 error. """
        payload = _valid_payload()
        del payload["student_id"]
        serializer = StudentOnboardingSerializer(data=payload)
        self.assertFalse(serializer.is_valid())
        self.assertIn("student_id", serializer.errors)

    def test_invalid_student_id_format_rejected(self):
        """ student_id not matching STU-XXXXX is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(student_id="INVALID-ID")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("student_id", serializer.errors)

    def test_invalid_email_rejected(self):
        """ Malformed email is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(email="not-an-email")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_invalid_department_rejected(self):
        """ Department not in choices is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(department="INVALID")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("department", serializer.errors)

    def test_gpa_above_max_rejected(self):
        """ GPA above 4.0 is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(gpa=4.5)
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("gpa", serializer.errors)

    def test_gpa_below_min_rejected(self):
        """ GPA below 0.0 is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(gpa=-0.5)
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("gpa", serializer.errors)

    def test_gpa_null_accepted(self):
        """ NULL GPA is acceptable (optional field). """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(gpa=None)
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_invalid_phone_format_rejected(self):
        """ Phone not in E.164 format is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(phone="1234567890")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("phone", serializer.errors)

    def test_valid_e164_phone_accepted(self):
        """ Phone in E.164 format is accepted. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(phone="+442071234567")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_consent_false_rejected(self):
        """ consent_data_processing = False is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(consent_data_processing=False)
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("consent_data_processing", serializer.errors)

    def test_invalid_region_rejected(self):
        """ Region not in (APAC, EMEA, AMER) is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(region="UNKNOWN")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("region", serializer.errors)

    def test_invalid_status_rejected(self):
        """ Status not in allowed choices is rejected. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(status="EXPELLED")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("status", serializer.errors)

    def test_enrollment_date_far_future_rejected(self):
        """ Enrollment date more than 1 year in the future is rejected. """
        future_date = (timezone.now().date() + timedelta(days=400)).isoformat()
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(enrollment_date=future_date)
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("enrollment_date", serializer.errors)

    def test_name_whitespace_trimmed(self):
        """ Full name is trimmed of excessive whitespace. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(full_name="  Jane   Doe  ")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["full_name"], "Jane Doe")

    def test_email_lowercased(self):
        """ Email is normalized to lowercase. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(email="Jane.Doe@University.EDU")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data["email"], "jane.doe@university.edu"
        )

    def test_graduated_without_gpa_rejected(self):
        """ Cross-field: GRADUATED status requires GPA. """
        serializer = StudentOnboardingSerializer(
            data=_valid_payload(status="GRADUATED", gpa=None)
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("gpa", serializer.errors)

    def test_duplicate_student_id_rejected(self):
        """ Duplicate student_id is rejected (unique constraint). """
        # Create first record
        serializer1 = StudentOnboardingSerializer(data=_valid_payload())
        self.assertTrue(serializer1.is_valid(), serializer1.errors)
        serializer1.save()

        # Attempt duplicate
        serializer2 = StudentOnboardingSerializer(
            data=_valid_payload(email="other@test.com")
        )
        self.assertFalse(serializer2.is_valid())
        self.assertIn("student_id", serializer2.errors)

    def test_ingested_at_is_read_only(self):
        """ ingested_at cannot be set by the client. """
        payload = _valid_payload()
        payload["ingested_at"] = "2020-01-01T00:00:00Z"
        serializer = StudentOnboardingSerializer(data=payload)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        record = serializer.save()
        # ingested_at should be auto-generated, not the submitted value
        self.assertNotEqual(
            record.ingested_at.year, 2020,
            "ingested_at should be auto-generated, not client-supplied",
        )


# 3. API Endpoint Integration Tests

class TestOnboardingAPI(APITestCase):
    """ Integration tests for the onboarding API endpoints. """

    def test_create_valid_record(self):
        """ POST /api/onboard/ with valid data returns 201. """
        response = self.client.post(
            "/api/onboard/",
            data=_valid_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["student_id"], "STU-12345")
        self.assertIn("ingested_at", response.data)

    def test_create_invalid_returns_400(self):
        """ POST /api/onboard/ with invalid data returns 400. """
        response = self.client.post(
            "/api/onboard/",
            data=_valid_payload(student_id="INVALID"),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("student_id", response.data)

    def test_list_records(self):
        """ GET /api/onboard/ returns paginated list. """
        # Create a record first
        self.client.post(
            "/api/onboard/",
            data=_valid_payload(),
            format="json",
        )
        response = self.client.get("/api/onboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)  # Paginated
        self.assertEqual(len(response.data["results"]), 1)

    def test_retrieve_record(self):
        """ GET /api/onboard/<pk>/ returns a single record. """
        create_response = self.client.post(
            "/api/onboard/",
            data=_valid_payload(),
            format="json",
        )
        pk = create_response.data["id"]
        response = self.client.get(f"/api/onboard/{pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["student_id"], "STU-12345")

    def test_dcyn_validate_endpoint(self):
        """ POST /api/onboard/validate/ returns DCYN report. """
        response = self.client.post(
            "/api/onboard/validate/",
            data=_valid_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("valid", response.data)
        self.assertIn("fields", response.data)
        self.assertTrue(response.data["valid"])

    def test_dcyn_validate_invalid_payload(self):
        """ POST /api/onboard/validate/ with bad data shows failures. """
        response = self.client.post(
            "/api/onboard/validate/",
            data=_valid_payload(student_id="BAD", region="INVALID"),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["valid"])
        self.assertFalse(response.data["fields"]["student_id"]["passed"])
        self.assertFalse(response.data["fields"]["region"]["passed"])

    def test_dcyn_schema_endpoint(self):
        """ GET /api/onboard/schema/ returns field specifications. """
        response = self.client.get("/api/onboard/schema/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("fields", response.data)
        field_names = [f["name"] for f in response.data["fields"]]
        self.assertIn("student_id", field_names)
        self.assertIn("region", field_names)
