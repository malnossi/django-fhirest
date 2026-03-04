# Django FHIRest

![](./django-fhirest.webp)

A reusable implementation of the [HL7 FHIR](https://www.hl7.org/fhir/) standard for healthcare interoperability in Python using [Django](https://www.djangoproject.com/) and [Django REST framework](https://www.django-rest-framework.org/).

## Requirements

- Python 3.11+
- Django 5.2+
- Django REST framework 3.16+

## Getting started

Clone the repository and set up a virtual environment:

```bash
git clone https://github.com/malnossi/django-fhirest
cd django-fhirest
uv sync --extra dev
```

Apply migrations:

```bash
python manage.py migrate
```

Start the development server:

```bash
python manage.py runserver
```

## Configuration

Register routes in `urls.py`:

```python
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from fhir.views import make_fhir_viewset

router = DefaultRouter()
router.register(r"Patient",     make_fhir_viewset("Patient"),     basename="patient")
router.register(r"Observation", make_fhir_viewset("Observation"), basename="observation")

urlpatterns = [
    path("fhir/", include(router.urls)),
]
```

Alternatively, use the generic catch-all router to serve all resource types automatically:

```python
urlpatterns = [
    path("fhir/", include("rest_fhir.urls")),
]
```

## FHIR interactions

| Interaction | Method   | URL                                 |
| ----------- | -------- | ----------------------------------- |
| create      | `POST`   | `/fhir/{type}/`                     |
| read        | `GET`    | `/fhir/{type}/{id}/`                |
| update      | `PUT`    | `/fhir/{type}/{id}/`                |
| delete      | `DELETE` | `/fhir/{type}/{id}/`                |
| search      | `GET`    | `/fhir/{type}/`                     |
| history     | `GET`    | `/fhir/{type}/{id}/_history/`       |
| vread       | `GET`    | `/fhir/{type}/{id}/_history/{vid}/` |

Search results are returned as a FHIR Bundle (`type: searchset`). Use `_count` to control page size (default 20, max 1000):

```
GET /fhir/Patient/?_count=10
```

## Example requests

Create a Patient:

```bash
curl -X POST http://localhost:8000/fhir/Patient/ \
  -H "Content-Type: application/json" \
  -d '{
  "resource_content":{
    "resourceType": "Patient",
    "active": true,
    "name": [{ "use": "official", "family": "Smith", "given": ["John"] }],
    "gender": "male",
    "birthDate": "1985-03-22"
  }}'
```

Create an Observation linked to a Patient:

```bash
curl -X POST http://localhost:8000/fhir/Observation/ \
  -H "Content-Type: application/json" \
  -d '{
  "resource_content":{
    "resourceType": "Observation",
    "status": "final",
    "code": {
      "coding": [{ "system": "http://loinc.org", "code": "8480-6", "display": "Systolic blood pressure" }]
    },
    "subject": { "reference": "Patient/{id}" },
    "valueQuantity": { "value": 118, "unit": "mmHg" }
  }
  }'
```

Read a resource:

```bash
curl http://localhost:8000/fhir/Patient/{id}/
```

Read a specific version:

```bash
curl http://localhost:8000/fhir/Patient/{id}/_history/1/
```

## Tests

Run the full test suite:

```bash
python manage.py test fhir.tests
```

The tests are split into three files:

- `tests/test_models.py` — resource creation, versioning, soft-delete behaviour
- `tests/test_serializers.py` — serializer validation and FHIR meta injection
- `tests/test_views.py` — all FHIR REST interactions end-to-end

To run a single file:

```bash
python manage.py test fhir.tests.test_models
python manage.py test fhir.tests.test_views
python manage.py test fhir.tests.test_serializers
```

To run a single test:

```bash
python manage.py test fhir.tests.test_views.TestFhirRead.test_read_returns_200
```

## License
![License: MIT License](https://img.shields.io/badge/License-mit-blue.svg)