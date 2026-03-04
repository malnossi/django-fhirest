from rest_framework.routers import DefaultRouter

from fhir.views import make_fhir_viewset

router = DefaultRouter()
router.register(r"Patient", make_fhir_viewset("Patient"), basename="patient")
router.register(
    r"Observation", make_fhir_viewset("Observation"), basename="observation"
)

urlpatterns = router.urls
