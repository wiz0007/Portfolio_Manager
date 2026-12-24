from rest_framework import serializers

from apps.market_data.models.instrument import Instrument
from apps.market_data.models.reference_data import InstrumentReferenceData


class InstrumentReferenceDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = InstrumentReferenceData
        fields = [
            'sector',
            'industry',
            'market_cap_category',
            'market_cap',
            'lot_size',
            'tick_size',
            'website',
            'details',
        ]


class InstrumentCompactReferenceDataSerializer(InstrumentReferenceDataSerializer):
    """Compact serializer omitting large mutual-fund composition arrays on list/search responses."""

    def to_representation(self, instance):
        data = super().to_representation(instance)
        details = data.get('details')
        if isinstance(details, dict) and 'composition' in details:
            trimmed = dict(details)
            trimmed.pop('composition', None)
            data['details'] = trimmed
        return data


class QuoteSerializer(serializers.Serializer):
    symbol = serializers.CharField(source='instrument.symbol', read_only=True)

    id = serializers.CharField(allow_null=True)
    instrument_id = serializers.CharField()
    price = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    open_price = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    high_price = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    low_price = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    close_price = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    volume = serializers.IntegerField(allow_null=True)
    change_amount = serializers.DecimalField(max_digits=18, decimal_places=4, allow_null=True)
    change_percent = serializers.DecimalField(max_digits=8, decimal_places=4, allow_null=True)
    provider = serializers.CharField()
    is_synthetic = serializers.BooleanField()
    interval = serializers.CharField()
    timestamp = serializers.DateTimeField(allow_null=True)
    currency = serializers.CharField()
    status = serializers.CharField()
    notes = serializers.CharField(allow_blank=True)


class InstrumentSerializer(serializers.ModelSerializer):
    reference_data = InstrumentCompactReferenceDataSerializer(read_only=True)
    latest_quote = serializers.SerializerMethodField()

    class Meta:
        model = Instrument
        fields = [
            'id',
            'symbol',
            'name',
            'asset_class',
            'product_type',
            'exchange',
            'currency',
            'isin',
            'scheme_code',
            'status',
            'is_active',
            'reference_data',
            'latest_quote',
            'created_at',
            'updated_at',
        ]

    def get_latest_quote(self, obj: Instrument):
        resolved_map = self.context.get('resolved_prices', {})
        resolved = resolved_map.get(obj.id)
        if resolved is None:
            quote = obj.latest_quote
            return QuoteSerializer(quote).data if quote else None
        if resolved.price is None:
            return {
                'instrument_id': str(obj.id), 'symbol': obj.symbol,
                'price': None, 'currency': resolved.currency,
                'status': resolved.status, 'source': resolved.source,
                'is_synthetic': resolved.is_synthetic, 'notes': resolved.notes,
            }
        return {
            'id': resolved.observation_id,
            'instrument_id': str(obj.id), 'symbol': obj.symbol,
            'price': str(resolved.price), 'open_price': None, 'high_price': None,
            'low_price': None, 'close_price': str(resolved.price), 'volume': None,
            'change_amount': None, 'change_percent': None,
            'provider': resolved.source, 'is_synthetic': resolved.is_synthetic,
            'interval': '1D', 'timestamp': resolved.effective_at,
            'currency': resolved.currency, 'status': resolved.status,
            'notes': resolved.notes, 'series_id': resolved.series_id,
            'observation_id': resolved.observation_id, 'data_version': resolved.data_version,
        }


class InstrumentDetailSerializer(InstrumentSerializer):
    reference_data = InstrumentReferenceDataSerializer(read_only=True)
    composition = serializers.SerializerMethodField()

    class Meta(InstrumentSerializer.Meta):
        fields = [*InstrumentSerializer.Meta.fields, 'composition']

    def get_composition(self, obj: Instrument):
        ref = getattr(obj, 'reference_data', None)
        if not ref or not isinstance(ref.details, dict):
            return None
        return ref.details.get('composition')
