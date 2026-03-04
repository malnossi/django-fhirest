"""
FHIR resource storage models.

Two tables mirror the FHIR versioning model:
  - Resource      – the *current* view of a resource (one row per logical id)
  - ResourceVersion – append-only audit trail (one row per version)
"""

import uuid
from typing import Any

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Resource(models.Model):
    """Current state of a FHIR resource."""

    id: models.UUIDField = models.UUIDField(
        default=uuid.uuid4,
        primary_key=True,
        help_text=_("The Logical Id of the resource"),
    )
    resource_type: models.CharField = models.CharField(
        max_length=45,
        help_text=_("Contains the resource type (e.g. Patient)"),
    )
    version_id: models.PositiveIntegerField = models.PositiveIntegerField(
        null=True,
        default=0,
        db_column="vid",
        help_text=_("This is the current Version Id of the resource"),
    )
    version: models.ForeignObject = models.ForeignObject(
        "ResourceVersion",
        null=True,
        on_delete=models.DO_NOTHING,
        from_fields=["id", "version_id"],
        to_fields=["resource_id", "version_id"],
        related_name="+",
    )
    published_at: models.DateTimeField = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Date that the first version of the resource was created"),
    )
    updated_at: models.DateTimeField = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Date that the most recent version of the resource was created"),
    )
    deleted_at: models.DateTimeField = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_(
            "If the most recent version of the resource is a delete, this "
            "contains the timestamp at which the resource was deleted. "
            "Otherwise, contains NULL."
        ),
    )

    class Meta:
        db_table = "fhir_resource"
        ordering = ["-published_at", "-updated_at"]
        verbose_name = _("resource")
        verbose_name_plural = _("resources")

    def __str__(self) -> str:
        return f"{self.resource_type}/{self.id}"

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def resource_id(self) -> uuid.UUID:
        return self.id  # type: ignore[return-value]

    @property
    def resource_content(self) -> dict[str, Any] | None:
        """Return resource JSON content, or None if the resource is deleted."""
        if self.deleted_at is None:
            return self.version.resource_content  # type: ignore[union-attr]
        return None

    @property
    def last_updated(self):
        return self.updated_at

    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    def save(  # type: ignore[override]
        self,
        *,
        resource_content: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        first = self._state.adding

        if resource_content:
            # Force the Logical Id into the payload and derive resource_type.
            resource_content = {"id": str(self.id), **resource_content}
            self.resource_type = resource_content["resourceType"]

        super().save(**kwargs)

        if resource_content:
            self.set_resource_version(resource_content=resource_content, first=first)

    def delete(  # type: ignore[override]
        self,
        using: str | None = None,
        keep_parents: bool = False,
    ) -> tuple[int, dict[str, int]]:
        self.set_resource_version(delete=True)
        return (2, {"rest_fhir.Resource": 1, "rest_fhir.ResourceVersion": 1})

    def set_resource_version(
        self,
        *,
        resource_content: dict[str, Any] | None = None,
        first: bool = False,
        delete: bool = False,
        **kwargs: Any,
    ) -> None:
        """Create a new history entry and update the resource's version pointer."""
        version_id = (self.version_id or 0) + 1
        deleted_at = timezone.now() if delete else None

        version: ResourceVersion = self.history.create(  # type: ignore[attr-defined]
            version_id=version_id,
            resource_content=resource_content,
            deleted_at=deleted_at,
        )

        self.version = version  # type: ignore[assignment]
        self.version_id = version_id
        self.updated_at = version.published_at

        if first:
            self.published_at = version.published_at

        if delete:
            self.deleted_at = version.deleted_at

        super().save(
            update_fields=[
                "version_id",
                "updated_at",
                "published_at",
                "deleted_at",
            ],
            **kwargs,
        )


class ResourceVersion(models.Model):
    """Append-only history entry for a FHIR resource."""

    id: models.AutoField = models.AutoField(
        primary_key=True,
        db_column="pid",
        help_text=_("The row Persistent Id"),
    )
    version_id: models.PositiveIntegerField = models.PositiveIntegerField(
        db_column="vid",
        help_text=_(
            "The specific version (starting with 1) of the resource that this "
            "row corresponds to"
        ),
    )
    resource: models.ForeignKey = models.ForeignKey(
        "Resource",
        on_delete=models.CASCADE,
        related_name="history",
        db_column="resource_id",
    )
    resource_content: models.JSONField = models.JSONField(
        null=True,
        blank=True,
        help_text=_("The actual full text of the resource being stored"),
    )
    published_at: models.DateTimeField = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Date that this version of the resource was created"),
    )
    deleted_at: models.DateTimeField = models.DateTimeField(
        null=True,
        blank=True,
        help_text=_(
            "Date that this version of the resource was marked as deleted. "
            "Deleted versions have no content."
        ),
    )

    class Meta:
        db_table = "fhir_resource_ver"
        constraints = [
            models.UniqueConstraint(
                fields=["resource", "version_id"],
                name="fhir_resource_ver_unique",
            ),
        ]
        ordering = ["resource", "version_id"]
        verbose_name = _("resource version")
        verbose_name_plural = _("resource versions")

    def __str__(self) -> str:
        return f"{self.resource_id}/{self.version_id}"

    @property
    def last_updated(self):
        return self.published_at
