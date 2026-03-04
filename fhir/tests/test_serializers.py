from django.test import TestCase

from fhir.models import Resource
from fhir.serializers import ResourceSerializer


PATIENT = {
    "resourceType": "Patient",
    "name": [{"family": "Doe", "given": ["Jane"]}],
}


class TestResourceSerializer(TestCase):
    def test_create_via_serializer(self):
        s = ResourceSerializer(data={"resource_content": PATIENT})
        self.assertTrue(s.is_valid(), s.errors)
        instance = s.save()

        self.assertIsInstance(instance, Resource)
        self.assertEqual(instance.resource_type, "Patient")

    def test_to_representation_injects_meta(self):
        r = Resource()
        r.save(resource_content=PATIENT)
        r.refresh_from_db()

        data = ResourceSerializer(r).data

        self.assertIn("meta", data)
        self.assertEqual(data["meta"]["versionId"], "1")

    def test_to_representation_merges_existing_meta(self):
        content = {**PATIENT, "meta": {"profile": ["http://example.com/profile"]}}
        r = Resource()
        r.save(resource_content=content)
        r.refresh_from_db()

        data = ResourceSerializer(r).data

        self.assertIn("profile", data["meta"])
        self.assertIn("versionId", data["meta"])
