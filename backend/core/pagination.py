"""Shared bounded DRF pagination helpers."""
from rest_framework.pagination import PageNumberPagination


class StandardResultsPagination(PageNumberPagination):
    """Default bounded page-number pagination for list endpoints."""

    page_size = 25
    page_size_query_param = 'page_size'
    max_page_size = 100
