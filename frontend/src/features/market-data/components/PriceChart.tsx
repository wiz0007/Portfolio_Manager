import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { HistoricalPoint } from '../types';

interface PriceChartProps {
  points: HistoricalPoint[];
  symbol?: string;
  currency?: string;
  selectedRange: string;
  onRangeChange: (range: string) => void;
  fallbackPrice?: string | null;
  fallbackTimestamp?: string | null;
  isLoading?: boolean;
  frameless?: boolean;
  className?: string;
}

const formatAxisPrice = (val: number, currency = 'INR'): string => {
  const sym = currency === 'INR' ? '₹' : `${currency} `;
  if (!Number.isFinite(val)) return '—';
  const abs = Math.abs(val);
  if (currency === 'INR') {
    if (abs >= 1e7) return `${sym}${(val / 1e7).toFixed(1)}Cr`;
    if (abs >= 1e5) return `${sym}${(val / 1e5).toFixed(1)}L`;
    if (abs >= 1e3) return `${sym}${Math.round(val).toLocaleString('en-IN')}`;
  } else {
    if (abs >= 1e9) return `${sym}${(val / 1e9).toFixed(1)}B`;
    if (abs >= 1e6) return `${sym}${(val / 1e6).toFixed(1)}M`;
    if (abs >= 1e3) return `${sym}${Math.round(val).toLocaleString('en-US')}`;
  }
  if (abs >= 100) return `${sym}${Math.round(val)}`;
  return `${sym}${val.toFixed(abs < 10 ? 2 : 1)}`;
};

export const PriceChart: React.FC<PriceChartProps> = React.memo(({
  points,
  symbol,
  currency = 'INR',
  selectedRange,
  onRangeChange,
  fallbackPrice = null,
  fallbackTimestamp = null,
  isLoading = false,
  frameless = false,
  className = '',
}) => {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const gradientId = useId();
  const hoverRafRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (hoverRafRef.current !== null) cancelAnimationFrame(hoverRafRef.current);
    };
  }, []);

  const ranges = ['1W', '1M', '3M', '6M', '1Y', 'ALL'];

  // Parse and sort points chronologically
  const sortedPoints = useMemo(() => {
    return [...points].sort(
      (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
    );
  }, [points]);

  const parsedFallback =
    fallbackPrice != null && fallbackPrice !== '' && !Number.isNaN(parseFloat(fallbackPrice))
      ? parseFloat(fallbackPrice)
      : null;

  const isCarryForwardOnly = sortedPoints.length === 0 && parsedFallback !== null;
  const isSingleOrFlat = useMemo(() => {
    if (isCarryForwardOnly || sortedPoints.length === 1) return true;
    if (sortedPoints.length <= 1) return false;
    let lo = Infinity;
    let hi = -Infinity;
    for (const pt of sortedPoints) {
      const val = parseFloat(pt.price);
      if (val < lo) lo = val;
      if (val > hi) hi = val;
    }
    return lo === hi;
  }, [isCarryForwardOnly, sortedPoints]);

  const { minPrice, maxPrice, startPrice, endPrice, isPositive, pathD, areaD, coordinates } =
    useMemo(() => {
      // Compact SVG viewBox: 800 x 180 matching top (y=12), mid (y=90), bottom (y=168) gridlines
      const width = 800;
      const height = 180;
      const paddingX = 8;
      const paddingY = 12;
      const midY = height / 2;

      if (sortedPoints.length === 0) {
        if (parsedFallback === null) {
          return {
            minPrice: 0,
            maxPrice: 0,
            startPrice: 0,
            endPrice: 0,
            isPositive: true,
            pathD: '',
            areaD: '',
            coordinates: [],
          };
        }

        const flatLine = `M ${paddingX.toFixed(1)} ${midY.toFixed(1)} L ${(width - paddingX).toFixed(1)} ${midY.toFixed(1)}`;
        const flatArea = `${flatLine} L ${(width - paddingX).toFixed(1)} ${height} L ${paddingX.toFixed(1)} ${height} Z`;
        const syntheticPoint: HistoricalPoint = {
          timestamp: fallbackTimestamp || new Date().toISOString(),
          price: String(parsedFallback),
          open_price: null,
          high_price: null,
          low_price: null,
          close_price: String(parsedFallback),
          volume: null,
          interval: '1D',
          is_synthetic: false,
        };
        return {
          minPrice: parsedFallback,
          maxPrice: parsedFallback,
          startPrice: parsedFallback,
          endPrice: parsedFallback,
          isPositive: true,
          pathD: flatLine,
          areaD: flatArea,
          coordinates: [
            { x: paddingX, y: midY, point: syntheticPoint },
            { x: width - paddingX, y: midY, point: syntheticPoint },
          ],
        };
      }

      if (sortedPoints.length === 1) {
        const onlyPrice = parseFloat(sortedPoints[0].price);
        const flatLine = `M ${paddingX.toFixed(1)} ${midY.toFixed(1)} L ${(width - paddingX).toFixed(1)} ${midY.toFixed(1)}`;
        const flatArea = `${flatLine} L ${(width - paddingX).toFixed(1)} ${height} L ${paddingX.toFixed(1)} ${height} Z`;
        return {
          minPrice: onlyPrice,
          maxPrice: onlyPrice,
          startPrice: onlyPrice,
          endPrice: onlyPrice,
          isPositive: true,
          pathD: flatLine,
          areaD: flatArea,
          coordinates: [
            { x: paddingX, y: midY, point: sortedPoints[0] },
            { x: width - paddingX, y: midY, point: sortedPoints[0] },
          ],
        };
      }

      const prices = sortedPoints.map((p) => parseFloat(p.price));
      const min = Math.min(...prices);
      const max = Math.max(...prices);
      const span = max - min;
      const start = prices[0];
      const end = prices[prices.length - 1];
      const positive = end >= start;

      const coords = sortedPoints.map((pt, idx) => {
        const x = paddingX + (idx / Math.max(1, sortedPoints.length - 1)) * (width - 2 * paddingX);
        const priceVal = parseFloat(pt.price);
        const y = span === 0
          ? midY
          : height - paddingY - ((priceVal - min) / span) * (height - 2 * paddingY);
        return { x, y, point: pt };
      });

      const lineCommands = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
      const areaCommands = `${lineCommands} L ${coords[coords.length - 1].x.toFixed(1)} ${height} L ${coords[0].x.toFixed(1)} ${height} Z`;

      return {
        minPrice: min,
        maxPrice: max,
        startPrice: start,
        endPrice: end,
        isPositive: positive,
        pathD: lineCommands,
        areaD: areaCommands,
        coordinates: coords,
      };
    }, [sortedPoints, parsedFallback, fallbackTimestamp]);

  const activeCoord = hoverIndex !== null && coordinates[hoverIndex] ? coordinates[hoverIndex] : null;
  const displayPoint = activeCoord
    ? activeCoord.point
    : sortedPoints.length > 0
      ? sortedPoints[sortedPoints.length - 1]
      : null;
  const displayPrice = displayPoint
    ? parseFloat(displayPoint.price)
    : parsedFallback ?? endPrice;
  const displayTimestamp = displayPoint?.timestamp || fallbackTimestamp || null;

  const totalChange = endPrice - startPrice;
  const totalChangePct = startPrice > 0 ? (totalChange / startPrice) * 100 : 0;
  const hasChartData = sortedPoints.length > 0 || parsedFallback !== null;
  const yAxisTop = isSingleOrFlat ? maxPrice * 1.01 : maxPrice;
  const yAxisMid = isSingleOrFlat ? maxPrice : (maxPrice + minPrice) / 2;
  const yAxisBottom = isSingleOrFlat ? minPrice * 0.99 : minPrice;

  const wrapperClasses = frameless
    ? `flex flex-col justify-between ${className}`
    : `p-4 rounded-xl border border-theme-border bg-theme-surface flex flex-col justify-between ${className}`;

  return (
    <div className={wrapperClasses}>
      {/* Header with Title, Price and Range Buttons */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2.5 mb-2">
        <div className="min-w-0">
          <div className="text-[11px] font-semibold text-theme-text-muted uppercase tracking-wider">
            {symbol ? `${symbol} Historical Performance` : 'Price History'}
          </div>
          <div className="flex flex-wrap items-baseline gap-2.5 mt-0.5">
            <span className="text-xl sm:text-2xl font-extrabold tracking-tight text-theme-text">
              {hasChartData
                ? new Intl.NumberFormat('en-IN', {
                    style: 'currency',
                    currency,
                    maximumFractionDigits: 2,
                  }).format(displayPrice)
                : '—'}
            </span>
            {sortedPoints.length > 1 && (
              <span
                className={`text-xs font-semibold ${
                  isPositive ? 'text-emerald-400' : 'text-rose-400'
                }`}
              >
                {totalChange >= 0 ? '+' : ''}
                {totalChange.toFixed(2)} ({isPositive ? '+' : ''}
                {totalChangePct.toFixed(2)}%)
              </span>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-theme-text-muted mt-0.5">
            {displayTimestamp && (
              <span>
                {new Date(displayTimestamp).toLocaleDateString('en-IN', {
                  month: 'short',
                  day: 'numeric',
                  year: 'numeric',
                })}
              </span>
            )}
            {isSingleOrFlat && hasChartData && (
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-theme-bg border border-theme-border text-theme-text-muted">
                Flat line at last recorded price
              </span>
            )}
          </div>
        </div>

        {/* Range Selector */}
        <div className="flex items-center gap-1 p-0.5 rounded-lg bg-theme-bg border border-theme-border self-start shrink-0">
          {ranges.map((r) => (
            <button
              key={r}
              onClick={() => onRangeChange(r)}
              className={`px-2 py-0.5 text-[11px] font-semibold rounded-md transition-all ${
                selectedRange === r
                  ? 'bg-theme-primary text-theme-text-inverse shadow-sm'
                  : 'text-theme-text-muted hover:text-theme-text hover:bg-theme-hover'
              }`}
            >
              {r}
            </button>
          ))}
        </div>
      </div>

      {/* Compact Chart Canvas with Left-Aligned Y-Axis Scale */}
      <div className="relative w-full h-40 sm:h-44 mt-1 flex items-stretch select-none">
        {isLoading ? (
          <div className="w-full h-full flex items-center justify-center text-xs text-theme-text-muted">
            <div className="animate-pulse">Loading market timeseries...</div>
          </div>
        ) : !hasChartData ? (
          <div className="w-full h-full flex items-center justify-center text-xs text-theme-text-muted">
            No historical data recorded for this instrument yet.
          </div>
        ) : (
          <>
            <div
              aria-label="Chart Y-axis price scale"
              className="w-11 sm:w-12 shrink-0 flex flex-col justify-between py-1.5 pr-1.5 text-right text-[9px] sm:text-[10px] leading-none font-medium tabular-nums text-theme-text-muted border-r border-theme-border/40"
            >
              <span>{formatAxisPrice(yAxisTop, currency)}</span>
              <span>{formatAxisPrice(yAxisMid, currency)}</span>
              <span>{formatAxisPrice(yAxisBottom, currency)}</span>
            </div>

            <div className="relative flex-1 min-w-0 h-full pl-1">
              <svg
                viewBox="0 0 800 180"
                preserveAspectRatio="none"
                className="w-full h-full cursor-crosshair"
                onMouseMove={(e) => {
                  if (coordinates.length === 0) return;
                  const rect = e.currentTarget.getBoundingClientRect();
                  if (rect.width <= 0) return;
                  const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                  const nextIdx = Math.round(ratio * (coordinates.length - 1));
                  if (hoverRafRef.current !== null) cancelAnimationFrame(hoverRafRef.current);
                  hoverRafRef.current = requestAnimationFrame(() => {
                    setHoverIndex((prev) => (prev === nextIdx ? prev : nextIdx));
                  });
                }}
                onMouseLeave={() => {
                  if (hoverRafRef.current !== null) cancelAnimationFrame(hoverRafRef.current);
                  setHoverIndex(null);
                }}
              >
                <defs>
                  <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                    <stop
                      offset="0%"
                      stopColor={isPositive ? '#10b981' : '#f43f5e'}
                      stopOpacity="0.22"
                    />
                    <stop
                      offset="100%"
                      stopColor={isPositive ? '#10b981' : '#f43f5e'}
                      stopOpacity="0.0"
                    />
                  </linearGradient>
                </defs>

                {/* Horizontal Gridlines aligned to Y-Axis ticks */}
                <line x1="0" y1="12" x2="800" y2="12" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
                <line x1="0" y1="90" x2="800" y2="90" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
                <line x1="0" y1="168" x2="800" y2="168" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />

                {/* Area under curve */}
                <path d={areaD} fill={`url(#${gradientId})`} />

                {/* Price Line */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={isPositive ? '#10b981' : '#f43f5e'}
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeDasharray={isSingleOrFlat ? '6 4' : undefined}
                  vectorEffect="non-scaling-stroke"
                />

                {/* Hover Crosshair line */}
                {activeCoord && (
                  <line
                    x1={activeCoord.x}
                    y1="0"
                    x2={activeCoord.x}
                    y2="180"
                    stroke="currentColor"
                    strokeOpacity="0.3"
                    strokeWidth="1"
                    strokeDasharray="3 3"
                    vectorEffect="non-scaling-stroke"
                  />
                )}
              </svg>

              {/* Circular endpoint / hover dot (HTML keeps 1:1 aspect ratio) */}
              {activeCoord ? (
                <span
                  aria-hidden="true"
                  className={`pointer-events-none absolute w-2.5 h-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white ${
                    isPositive ? 'bg-emerald-500' : 'bg-rose-500'
                  }`}
                  style={{
                    left: `${(activeCoord.x / 800) * 100}%`,
                    top: `${(activeCoord.y / 180) * 100}%`,
                  }}
                />
              ) : (
                isSingleOrFlat &&
                coordinates.length > 0 && (
                  <span
                    aria-hidden="true"
                    className={`pointer-events-none absolute w-2 h-2 -translate-x-1/2 -translate-y-1/2 rounded-full ${
                      isPositive ? 'bg-emerald-500' : 'bg-rose-500'
                    }`}
                    style={{
                      left: `${(coordinates[coordinates.length - 1].x / 800) * 100}%`,
                      top: `${(coordinates[coordinates.length - 1].y / 180) * 100}%`,
                    }}
                  />
                )
              )}
            </div>
          </>
        )}
      </div>

      {/* Footer Metrics */}
      <div className="mt-2 pt-2 border-t border-theme-border/60 flex items-center justify-between text-[11px] text-theme-text-muted">
        <div>
          <span>Low: </span>
          <span className="font-semibold text-theme-text">
            {hasChartData ? `₹${minPrice.toFixed(2)}` : '—'}
          </span>
        </div>
        <div>
          <span>High: </span>
          <span className="font-semibold text-theme-text">
            {hasChartData ? `₹${maxPrice.toFixed(2)}` : '—'}
          </span>
        </div>
      </div>
    </div>
  );
});
