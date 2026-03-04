"""
FHIR serializers.

ResourceSerializer handles the transparent JSON pass-through that FHIR
requires: incoming JSON is stored verbatim; outgoing JSON is the stored
resource_content enriched with FHIR meta information.
"""

from __future__ import annotations

from typing import Any

from rest_framework import serializers

from .models import Resource, ResourceVersion


class FhirMetaSerializer(serializers.Serializer):
    """Represents the FHIR meta element embedded in every resource."""

    versionId = serializers.SerializerMethodField()
    lastUpdated = serializers.SerializerMethodField()

    def get_versionId(self, obj: Resource) -> str:
        return str(obj.version_id)

    def get_lastUpdated(self, obj: Resource) -> str:
        return obj.last_updated.isoformat()


class ResourceVersionSerializer(serializers.ModelSerializer):
    """Read-only serializer for a single version in the history list."""

    class Meta:
        model = ResourceVersion
        fields = ["version_id", "published_at", "deleted_at", "resource_content"]
        read_only_fields = fields


class ResourceSerializer(serializers.ModelSerializer):
    """
    Main FHIR resource serializer.

    On write  – accepts raw FHIR JSON; delegates persistence to Resource.save().
    On read   – returns the stored resource_content with meta injected.
    """

    resource_content = serializers.JSONField(write_only=True, required=True)

    class Meta:
        model = Resource
        fields = [
            "id",
            "resource_type",
            "version_id",
            "published_at",
            "updated_at",
            "deleted_at",
            "resource_content",
        ]
        read_only_fields = [
            "id",
            "resource_type",
            "version_id",
            "published_at",
            "updated_at",
            "deleted_at",
        ]

    # ------------------------------------------------------------------
    # Write path
    # ------------------------------------------------------------------

    def create(self, validated_data: dict[str, Any]) -> Resource:
        resource_content = validated_data.pop("resource_content")
        resource = Resource(**validated_data)
        resource.save(resource_content=resource_content)
        return resource

    def update(self, instance: Resource, validated_data: dict[str, Any]) -> Resource:
        resource_content = validated_data.pop("resource_content", None)
        instance.save(resource_content=resource_content)
        return instance

    # ------------------------------------------------------------------
    # Read path – return FHIR JSON with meta injected
    # ------------------------------------------------------------------

    def to_representation(self, instance: Resource) -> dict[str, Any]:
        content: dict[str, Any] = instance.resource_content or {}
        meta = {
            "versionId": str(instance.version_id),
            "lastUpdated": instance.last_updated.isoformat(),
        }
        # Merge meta into any existing meta block.
        existing_meta = content.get("meta", {}) or {}
        content["meta"] = {**existing_meta, **meta}
        return content
