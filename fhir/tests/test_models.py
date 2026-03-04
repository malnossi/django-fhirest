from django.test import TestCase

from fhir.models import Resource, ResourceVersion


PATIENT_CONTENT = {
    "resourceType": "Patient",
    "name": [{"family": "Smith", "given": ["John"]}],
}


class TestResourceCreate(TestCase):
    def test_creates_resource_and_first_version(self):
        r = Resource()
        r.save(resource_content=PATIENT_CONTENT)

        self.assertEqual(r.resource_type, "Patient")
        self.assertEqual(r.version_id, 1)
        self.assertIsNone(r.deleted_at)
        self.assertEqual(ResourceVersion.objects.filter(resource=r).count(), 1)

    def test_resource_content_includes_logical_id(self):
        r = Resource()
        r.save(resource_content=PATIENT_CONTENT)

        self.assertEqual(r.version.resource_content["id"], str(r.id))

    def test_str_representation(self):
        r = Resource()
        r.save(resource_content=PATIENT_CONTENT)

        self.assertEqual(str(r), f"Patient/{r.id}")


class TestResourceUpdate(TestCase):
    def setUp(self):
        self.resource = Resource()
        self.resource.save(resource_content=PATIENT_CONTENT)

    def test_update_increments_version(self):
        updated = {**PATIENT_CONTENT, "name": [{"family": "Jones"}]}
        self.resource.save(resource_content=updated)
        self.resource.refresh_from_db()

        self.assertEqual(self.resource.version_id, 2)
        self.assertEqual(
            ResourceVersion.objects.filter(resource=self.resource).count(), 2
        )

    def test_update_preserves_published_at(self):
        original_published = self.resource.published_at
        self.resource.save(resource_content=PATIENT_CONTENT)
        self.resource.refresh_from_db()

        self.assertEqual(self.resource.published_at, original_published)


class TestResourceDelete(TestCase):
    def setUp(self):
        self.resource = Resource()
        self.resource.save(resource_content=PATIENT_CONTENT)

    def test_delete_sets_deleted_at(self):
        self.resource.delete()
        self.resource.refresh_from_db()

        self.assertIsNotNone(self.resource.deleted_at)

    def test_delete_returns_correct_count(self):
        result = self.resource.delete()

        self.assertEqual(
            result, (2, {"rest_fhir.Resource": 1, "rest_fhir.ResourceVersion": 1})
        )

    def test_resource_content_is_none_after_delete(self):
        self.resource.delete()
        self.resource.refresh_from_db()

        self.assertIsNone(self.resource.resource_content)


class TestResourceVersionUniqueness(TestCase):
    def test_unique_constraint(self):
        from django.db import IntegrityError

        r = Resource()
        r.save(resource_content=PATIENT_CONTENT)

        with self.assertRaises(IntegrityError):
            ResourceVersion.objects.create(
                resource=r,
                version_id=1,  # duplicate
                resource_content=PATIENT_CONTENT,
            )
