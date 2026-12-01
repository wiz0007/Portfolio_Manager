from datetime import date

from rest_framework import serializers

ALLOWED_FOCUS_AREAS = {'', 'overview', 'performance', 'allocation', 'risk', 'holdings'}


class AIExplainRequestSerializer(serializers.Serializer):
    portfolio_id = serializers.UUIDField(
        required=True,
        help_text="UUID of the portfolio to analyze."
    )
    investment_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional UUID of a specific investment holding to focus the explanation on."
    )
    question = serializers.CharField(
        required=True,
        min_length=3,
        max_length=1000,
        help_text="The user's analytical question regarding their portfolio or holding."
    )
    focus_area = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=100,
        default="",
        help_text="Optional focus area ('overview', 'performance', 'allocation', 'risk', 'holdings')."
    )
    as_of_date = serializers.DateField(
        required=False,
        allow_null=True,
        default=None,
        help_text="Optional historical date (YYYY-MM-DD) for point-in-time explanation."
    )

    def validate_as_of_date(self, value):
        if value and value > date.today():
            raise serializers.ValidationError("Historical as_of_date cannot be in the future.")
        return value

    def validate_focus_area(self, value):
        if not value:
            return ""
        clean_val = value.strip().lower()
        if clean_val not in ALLOWED_FOCUS_AREAS:
            raise serializers.ValidationError(
                f"Invalid focus_area '{value}'. Allowed areas: {', '.join(sorted(ALLOWED_FOCUS_AREAS - {''}))}."
            )
        return clean_val


class AIExplanationOutputSerializer(serializers.Serializer):
    answer = serializers.CharField(
        help_text="Plain-language educational explanation grounded strictly in verified portfolio data."
    )
    key_points = serializers.ListField(
        child=serializers.CharField(),
        help_text="Bullet points summarizing core analytical findings."
    )
    limitations = serializers.ListField(
        child=serializers.CharField(),
        help_text="Caveats regarding missing valuations, data completeness, or currency boundaries."
    )
    referenced_metrics = serializers.ListField(
        child=serializers.CharField(),
        help_text="Context metric identifiers explicitly cited in the narrative."
    )
    disclaimer = serializers.CharField(
        help_text="Mandatory regulatory non-advisory disclosure."
    )


class AIUsageSerializer(serializers.Serializer):
    model = serializers.CharField(help_text="OpenAI model identifier used.")
    latency_seconds = serializers.FloatField(help_text="Server-to-OpenAI request round-trip latency.")
    prompt_tokens = serializers.IntegerField(help_text="Tokens consumed by context and prompt.")
    completion_tokens = serializers.IntegerField(help_text="Tokens generated in explanation.")
    total_tokens = serializers.IntegerField(help_text="Total tokens consumed.")
    is_configured = serializers.BooleanField(help_text="Whether OpenAI provider is active.")
    daily_quota_remaining = serializers.IntegerField(
        required=False,
        help_text="Remaining AI requests available for the current user today."
    )


class AIExplainResponseSerializer(serializers.Serializer):
    explanation = AIExplanationOutputSerializer(help_text="Structured explanation payload.")
    usage = AIUsageSerializer(help_text="Execution and token usage telemetry.")


class AIStatusResponseSerializer(serializers.Serializer):
    enabled = serializers.BooleanField(
        default=False,
        help_text="Whether AI insights feature is currently enabled on the platform."
    )
    status = serializers.CharField(
        help_text="Operational status: 'enabled' or 'disabled'."
    )
    code = serializers.CharField(
        help_text="Status code: 'AI_FEATURE_ENABLED' or 'AI_FEATURE_DISABLED'."
    )
    message = serializers.CharField(
        help_text="Human-readable status summary."
    )
    is_configured = serializers.BooleanField(
        help_text="Whether the OpenAI API key is properly configured on the server."
    )
    model = serializers.CharField(
        help_text="Configured OpenAI model identifier."
    )
    daily_quota = serializers.IntegerField(
        help_text="Maximum allowed AI explanation requests per user per day."
    )
