from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.response import Response

from apps.portfolios.api.v1.serializers import PortfolioSerializer
from apps.portfolios.models import Portfolio
from core.permissions import IsAuthenticatedAndEmailVerified as IsAuthenticated


class PortfolioListCreateView(generics.ListCreateAPIView):
    """
    List all portfolios belonging to the authenticated user, or create a new portfolio.
    Guarantees strict ownership isolation so users can never see other users' portfolios.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PortfolioSerializer

    def get_queryset(self):
        qs = Portfolio.objects.filter(user=self.request.user)
        include_archived = self.request.query_params.get('include_archived', '').lower() in ('true', '1', 't')
        if not include_archived:
            qs = qs.filter(is_archived=False)
        return qs.order_by('-created_at')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @extend_schema(
        summary="List User Portfolios",
        description="Returns all portfolios owned by the currently authenticated user.",
        responses={200: PortfolioSerializer(many=True)},
        tags=["Portfolios"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create Portfolio",
        description="Creates a new portfolio bound exclusively to the authenticated user.",
        request=PortfolioSerializer,
        responses={
            201: PortfolioSerializer,
            400: OpenApiResponse(description="Validation error"),
        },
        tags=["Portfolios"],
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class PortfolioDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a specific portfolio owned by the authenticated user.
    Attempts to access another user's portfolio return 404 without leaking existence.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = PortfolioSerializer
    lookup_field = 'id'

    def get_queryset(self):
        return Portfolio.objects.filter(user=self.request.user)

    @extend_schema(
        summary="Retrieve Portfolio",
        description="Retrieves portfolio metadata for the given UUID owned by the user.",
        responses={
            200: PortfolioSerializer,
            404: OpenApiResponse(description="Portfolio not found or unauthorized"),
        },
        tags=["Portfolios"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Update Portfolio",
        description="Updates portfolio name, description, or base currency.",
        request=PortfolioSerializer,
        responses={
            200: PortfolioSerializer,
            400: OpenApiResponse(description="Validation error"),
            404: OpenApiResponse(description="Portfolio not found or unauthorized"),
        },
        tags=["Portfolios"],
    )
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        with transaction.atomic(using='default'):
            instance = get_object_or_404(
                Portfolio.objects.select_for_update().filter(user=request.user),
                id=self.kwargs.get(self.lookup_field),
            )
            if instance.is_archived:
                return Response(
                    {'detail': 'Archived portfolios are read-only and cannot be modified.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            partial = kwargs.pop('partial', False)
            serializer = self.get_serializer(instance, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data)

    @extend_schema(
        summary="Delete Portfolio",
        description="Deletes a portfolio owned by the authenticated user.",
        responses={
            204: OpenApiResponse(description="Portfolio deleted successfully"),
            404: OpenApiResponse(description="Portfolio not found or unauthorized"),
        },
        tags=["Portfolios"],
    )
    def delete(self, request, *args, **kwargs):
        with transaction.atomic(using='default'):
            instance = get_object_or_404(
                Portfolio.objects.select_for_update().filter(user=request.user),
                id=self.kwargs.get(self.lookup_field),
            )
            if instance.is_archived:
                return Response(
                    {'detail': 'Archived portfolios are read-only and cannot be deleted.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if instance.investments.exists() or instance.investment_transactions.exists():
                return Response(
                    {'detail': 'A portfolio containing investments or financial transactions cannot be deleted. Archive functionality must be used instead.'},
                    status=status.HTTP_409_CONFLICT,
                )
            self.perform_destroy(instance)
            return Response(status=status.HTTP_204_NO_CONTENT)
