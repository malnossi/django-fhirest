from rest_framework import status
from rest_framework.test import APITestCase

from fhir.models import Resource


PATIENT_CONTENT = {
    "resourceType": "Patient",
    "name": [{"family": "Smith", "given": ["John"]}],
}

OBSERVATION_CONTENT = {
    "resourceType": "Observation",
    "status": "final",
    "code": {
        "coding": [
            {
                "system": "http://loinc.org",
                "code": "8480-6",
                "display": "Systolic blood pressure",
            }
        ]
    },
    "subject": {
        "reference": "Patient/68e8a490-adff-467d-ac2b-56308d08ed97",
        "display": "John Smith",
    },
    "valueQuantity": {"value": 118, "unit": "mmHg"},
}


class TestFhirCreate(APITestCase):
    def test_create_patient_returns_201(self):
        response = self.client.post(
            "/fhir/Patient/", data={"resource_content": PATIENT_CONTENT}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_create_returns_location_header(self):
        response = self.client.post(
            "/fhir/Patient/", data={"resource_content": PATIENT_CONTENT}, format="json"
        )
        self.assertIn("Location", response.headers)

    def test_create_response_contains_meta(self):
        response = self.client.post(
            "/fhir/Patient/", data={"resource_content": PATIENT_CONTENT}, format="json"
        )
        self.assertEqual(response.json()["meta"]["versionId"], "1")

    def test_create_observation_returns_201(self):
        response = self.client.post(
            "/fhir/Observation/",
            data={"resource_content": OBSERVATION_CONTENT},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)


class TestFhirRead(APITestCase):
    def setUp(self):
        self.patient = Resource()
        self.patient.save(resource_content=PATIENT_CONTENT)

    def test_read_returns_200(self):
        response = self.client.get(f"/fhir/Patient/{self.patient.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_read_returns_resource_content(self):
        response = self.client.get(f"/fhir/Patient/{self.patient.id}/")
        data = response.json()
        self.assertEqual(data["resourceType"], "Patient")
        self.assertIn("meta", data)

    def test_read_deleted_returns_410(self):
        self.patient.delete()
        response = self.client.get(f"/fhir/Patient/{self.patient.id}/")
        self.assertEqual(response.status_code, status.HTTP_410_GONE)


class TestFhirDelete(APITestCase):
    def setUp(self):
        self.patient = Resource()
        self.patient.save(resource_content=PATIENT_CONTENT)

    def test_delete_returns_204(self):
        response = self.client.delete(f"/fhir/Patient/{self.patient.id}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_deleted_resource_excluded_from_list(self):
        self.client.delete(f"/fhir/Patient/{self.patient.id}/")
        response = self.client.get("/fhir/Patient/")
        self.assertEqual(response.json()["total"], 0)


class TestFhirHistory(APITestCase):
    def setUp(self):
        self.patient = Resource()
        self.patient.save(resource_content=PATIENT_CONTENT)

    def test_history_returns_bundle(self):
        self.patient.save(resource_content={**PATIENT_CONTENT, "active": True})
        response = self.client.get(f"/fhir/Patient/{self.patient.id}/_history/")
        data = response.json()

        self.assertEqual(data["resourceType"], "Bundle")
        self.assertEqual(data["type"], "history")
        self.assertEqual(data["total"], 2)

    def test_vread_returns_specific_version(self):
        response = self.client.get(f"/fhir/Patient/{self.patient.id}/_history/1/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["version_id"], 1)
