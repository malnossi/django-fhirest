"""
FHIR-compliant pagination.

Wraps list results in a FHIR Bundle resource instead of the standard DRF
envelope, as required by the HL7 FHIR specification.
"""

from __future__ import annotations

from typing import Any

from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination


class FhirBundlePagination(PageNumberPagination):
    """
    Paginates search results as a FHIR Bundle (type = searchset).

    Response shape::

        {
          "resourceType": "Bundle",
          "type": "searchset",
          "total": 42,
          "link": [
            {"relation": "self",     "url": "..."},
            {"relation": "next",     "url": "..."},   # omitted on last page
            {"relation": "previous", "url": "..."},   # omitted on first page
          ],
          "entry": [
            {"resource": { ... }},
            ...
          ]
        }
    """

    page_size = 20
    page_size_query_param = "_count"
    max_page_size = 1000

    def get_paginated_response(self, data: list[Any]) -> Response:
        links: list[dict[str, str]] = [
            {"relation": "self", "url": self.request.build_absolute_uri()}
        ]

        if self.get_next_link():
            links.append({"relation": "next", "url": self.get_next_link()})  # type: ignore[arg-type]

        if self.get_previous_link():
            links.append({"relation": "previous", "url": self.get_previous_link()})  # type: ignore[arg-type]

        return Response(
            {
                "resourceType": "Bundle",
                "type": "searchset",
                "total": self.page.paginator.count,
                "link": links,
                "entry": [{"resource": item} for item in data],
            }
        )

    def get_paginated_response_schema(self, schema: dict[str, Any]) -> dict[str, Any]:  # type: ignore[override]
        return {
            "type": "object",
            "required": ["resourceType", "type", "total", "entry"],
            "properties": {
                "resourceType": {"type": "string", "example": "Bundle"},
                "type": {"type": "string", "example": "searchset"},
                "total": {"type": "integer"},
                "link": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "relation": {"type": "string"},
                            "url": {"type": "string", "format": "uri"},
                        },
                    },
                },
                "entry": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"resource": schema},
                    },
                },
            },
        }
