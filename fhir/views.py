"""
FHIR REST interaction views.

Implements the core FHIR interactions:
  - read        GET  /{type}/{id}
  - vread       GET  /{type}/{id}/_history/{vid}
  - update      PUT  /{type}/{id}
  - delete      DELETE /{type}/{id}
  - create      POST /{type}
  - search      GET  /{type}
  - history     GET  /{type}/{id}/_history
"""

from __future__ import annotations

from typing import Any

from django.http import Http404
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from .models import Resource, ResourceVersion
from .pagination import FhirBundlePagination
from .serializers import (
    ResourceSerializer,
    ResourceVersionSerializer,
)


class FhirResourceViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    GenericViewSet,
):
    """
    ViewSet providing FHIR REST interactions for a given resource type.

    Register with a router and set ``resource_type`` on the subclass, or pass
    it as a ``queryset`` filter when registering::

        router.register(r"Patient", PatientViewSet, basename="patient")

    Alternatively, use the factory :func:`make_fhir_viewset` to create a
    resource-type–scoped viewset on the fly.
    """

    queryset = Resource.objects.select_related("version").all()
    serializer_class = ResourceSerializer
    pagination_class = FhirBundlePagination
    lookup_field = "id"

    # Subclasses or registration can narrow to a single resource type.
    resource_type: str | None = None

    # ------------------------------------------------------------------
    # Queryset helpers
    # ------------------------------------------------------------------

    def get_queryset(self):
        qs = super().get_queryset()
        if self.resource_type:
            qs = qs.filter(resource_type=self.resource_type)
        # Exclude deleted resources from reads/searches (soft-delete semantics).
        if self.action == "list":
            qs = qs.filter(deleted_at__isnull=True)
        return qs

    # ------------------------------------------------------------------
    # FHIR read/vread
    # ------------------------------------------------------------------

    def retrieve(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """FHIR read interaction."""
        instance = self.get_object()
        if instance.deleted_at is not None:
            return Response(
                {
                    "resourceType": "OperationOutcome",
                    "issue": [
                        {
                            "severity": "error",
                            "code": "deleted",
                            "details": {"text": "Resource has been deleted."},
                        }
                    ],
                },
                status=status.HTTP_410_GONE,
            )
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(
        detail=True,
        methods=["get"],
        url_path=r"_history/(?P<version_id>[0-9]+)",
        url_name="vread",
    )
    def vread(self, request: Request, version_id: str, **kwargs: Any) -> Response:
        """FHIR vread interaction – returns a specific version."""
        resource = self.get_object()
        try:
            version = resource.history.get(version_id=int(version_id))
        except ResourceVersion.DoesNotExist:
            raise Http404

        serializer = ResourceVersionSerializer(version)
        return Response(serializer.data)

    # ------------------------------------------------------------------
    # FHIR history
    # ------------------------------------------------------------------

    @action(detail=True, methods=["get"], url_path="_history", url_name="history")
    def history(self, request: Request, **kwargs: Any) -> Response:
        """FHIR history interaction – returns all versions of a resource."""
        resource = self.get_object()
        versions = resource.history.order_by("version_id")
        serializer = ResourceVersionSerializer(versions, many=True)

        # Wrap in a FHIR Bundle.
        return Response(
            {
                "resourceType": "Bundle",
                "type": "history",
                "total": versions.count(),
                "entry": [{"resource": item} for item in serializer.data],
            }
        )

    # ------------------------------------------------------------------
    # FHIR delete (soft-delete via set_resource_version)
    # ------------------------------------------------------------------

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """FHIR delete interaction."""
        instance = self.get_object()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # ------------------------------------------------------------------
    # FHIR create – returns 201 with Location header
    # ------------------------------------------------------------------

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance: Resource = serializer.save()
        headers = self._location_headers(instance)
        return Response(
            serializer.data, status=status.HTTP_201_CREATED, headers=headers
        )

    def _location_headers(self, instance: Resource) -> dict[str, str]:
        location = self.request.build_absolute_uri(
            f"/{instance.resource_type}/{instance.id}/_history/{instance.version_id}"
        )
        return {
            "Location": location,
            "ETag": f'W/"{instance.version_id}"',
            "Last-Modified": instance.last_updated.strftime(
                "%a, %d %b %Y %H:%M:%S GMT"
            ),
        }


def make_fhir_viewset(resource_type: str) -> type[FhirResourceViewSet]:
    """
    Factory that returns a ViewSet class scoped to a single FHIR resource type.

    Usage::

        PatientViewSet = make_fhir_viewset("Patient")
        router.register(r"Patient", PatientViewSet, basename="patient")
    """
    return type(
        f"{resource_type}ViewSet",
        (FhirResourceViewSet,),
        {"resource_type": resource_type},
    )
