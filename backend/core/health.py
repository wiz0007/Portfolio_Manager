import logging

from django.db import connections
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.admin_panel.permissions import IsAdminStaffUser

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """
    System health check endpoint verifying application availability and dual database connectivity.
    Returns 200 OK when both default and market_data databases are accessible.
    Returns 503 Service Unavailable when either database cannot be reached.
    Guarantees no internal database errors, credentials, or hostnames are leaked.
    """

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="System Health Check",
        description="Reports application availability and database connectivity across default and market_data aliases.",
        responses={
            200: OpenApiResponse(description="System and databases healthy"),
            503: OpenApiResponse(description="Database unavailable"),
        },
        tags=["System"],
    )
    def get(self, request):
        try:
            for alias in ('default', 'market_data'):
                if alias not in connections:
                    logger.error("Required database alias '%s' is not configured", alias)
                    return Response(
                        {"status": "unhealthy", "database": "unavailable"},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                connections[alias].ensure_connection()

            return Response(
                {"status": "healthy", "database": "connected"},
                status=status.HTTP_200_OK,
            )
        except Exception:
            logger.exception("Health check database probe failed")
            return Response(
                {"status": "unhealthy", "database": "unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )


class HealthObservabilityView(APIView):
    """
    Staff-only operational observability endpoint exposing dual database status,
    outbox queue depths, and market data scheduler state (G30).
    """

    permission_classes = [IsAdminStaffUser]

    @extend_schema(
        summary="System Operational Observability",
        description="Staff-only diagnostics reporting dual DB connectivity, outbox backlog, and scheduler job states.",
        responses={
            200: OpenApiResponse(description="Observability snapshot"),
            503: OpenApiResponse(description="Database unavailable"),
        },
        tags=["System"],
    )
    def get(self, request):
        try:
            for alias in ('default', 'market_data'):
                if alias not in connections:
                    return Response(
                        {"status": "unhealthy", "database": "unavailable"},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )
                connections[alias].ensure_connection()

            outbox_stats = {}
            scheduler_stats = {}
            try:
                from apps.market_data.models.publication_event import MarketDataPublicationEvent
                from apps.market_data.models.sync_event import InstrumentSyncEvent
                from apps.market_data.services.scheduler_service import MarketDataSchedulerService

                sync_pending = InstrumentSyncEvent.objects.using('default').filter(status='PENDING').count()
                pub_pending = MarketDataPublicationEvent.objects.using('market_data').filter(status='PENDING').count()
                outbox_stats = {
                    "pending_sync_events": sync_pending,
                    "pending_publication_events": pub_pending,
                }

                jobs_state = {}
                for job_name in MarketDataSchedulerService.JOBS:
                    st = MarketDataSchedulerService.get_job_state(job_name)
                    jobs_state[job_name] = {
                        "lock_status": st.get("lock_status", "IDLE"),
                        "last_successful_at": st.get("last_successful_at"),
                        "failed_count": st.get("failed_count", 0),
                        "failure_category": st.get("failure_category"),
                    }
                scheduler_stats = {"jobs": jobs_state}
            except Exception as obs_err:
                logger.info("Observability metrics probe skipped: %s", obs_err)

            return Response(
                {
                    "status": "healthy",
                    "databases": {
                        "default": "connected",
                        "market_data": "connected",
                    },
                    "outbox": outbox_stats,
                    "scheduler": scheduler_stats,
                },
                status=status.HTTP_200_OK,
            )
        except Exception:
            logger.exception("Observability database probe failed")
            return Response(
                {"status": "unhealthy", "database": "unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
