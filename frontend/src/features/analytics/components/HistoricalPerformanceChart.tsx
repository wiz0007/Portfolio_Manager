import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { PortfolioTimeSeriesPoint } from '../types';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from '../pages/AnalyticsPage.module.css';

interface HistoricalPerformanceChartProps {
  points: PortfolioTimeSeriesPoint[];
  currency?: string;
  title?: string;
  className?: string;
}

const formatAxisCurrency = (val: number, currency = 'INR'): string => {
  const sym = currency === 'INR' ? '₹' : `${currency} `;
  if (!Number.isFinite(val)) return '—';
  const sign = val < 0 ? '-' : '';
  const abs = Math.abs(val);
  if (currency === 'INR') {
    if (abs >= 1e7) return `${sign}${sym}${(abs / 1e7).toFixed(1)}Cr`;
    if (abs >= 1e5) return `${sign}${sym}${(abs / 1e5).toFixed(1)}L`;
    if (abs >= 1e3) return `${sign}${sym}${Math.round(abs).toLocaleString('en-IN')}`;
  } else {
    if (abs >= 1e9) return `${sign}${sym}${(abs / 1e9).toFixed(1)}B`;
    if (abs >= 1e6) return `${sign}${sym}${(abs / 1e6).toFixed(1)}M`;
    if (abs >= 1e3) return `${sign}${sym}${Math.round(abs).toLocaleString('en-US')}`;
  }
  return `${sign}${sym}${Math.round(abs)}`;
};

export const HistoricalPerformanceChart: React.FC<HistoricalPerformanceChartProps> = React.memo(({
  points,
  currency = 'INR',
  title = 'Portfolio Growth History',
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

  const sortedPoints = useMemo(() => {
    return [...points].sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime());
  }, [points]);

  const { coordinates, pathVal, areaVal, pathCap, yMin, yMax } = useMemo(() => {
    if (sortedPoints.length === 0) {
      return { coordinates: [], pathVal: '', areaVal: '', pathCap: '', yMin: 0, yMax: 0 };
    }

    const values = sortedPoints.map((p) => parseFloat(p.market_value));
    const capitals = sortedPoints.map((p) => parseFloat(p.invested_capital));
    const all = [...values, ...capitals];

    const rawMin = Math.min(...all);
    const rawMax = Math.max(...all);
    const min = rawMin === rawMax ? rawMin * 0.98 : rawMin;
    const max = rawMin === rawMax ? rawMax * 1.02 : rawMax;
    const range = max - min || 1;

    const width = 800;
    const height = 180;
    const padX = 8;
    const padY = 12;

    const coords = sortedPoints.map((pt, idx) => {
      const x = padX + (idx / Math.max(1, sortedPoints.length - 1)) * (width - 2 * padX);
      const val = parseFloat(pt.market_value);
      const cap = parseFloat(pt.invested_capital);
      const yVal = height - padY - ((val - min) / range) * (height - 2 * padY);
      const yCap = height - padY - ((cap - min) / range) * (height - 2 * padY);
      return { x, yVal, yCap, point: pt };
    });

    const valLine = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.yVal.toFixed(1)}`).join(' ');
    const capLine = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.yCap.toFixed(1)}`).join(' ');
    const valArea = `${valLine} L ${coords[coords.length - 1].x.toFixed(1)} ${height} L ${coords[0].x.toFixed(1)} ${height} Z`;

    return {
      coordinates: coords,
      pathVal: valLine,
      areaVal: valArea,
      pathCap: capLine,
      yMin: min,
      yMax: max,
    };
  }, [sortedPoints]);

  if (sortedPoints.length === 0) {
    return (
      <section className={`${sectionStyles.panel} ${sectionStyles.stateCompact} ${className}`.trim()}>
        <div className={sectionStyles.stateTitle}>{title}</div>
        <div className={sectionStyles.stateDesc}>
          No historical performance data recorded for the selected period.
        </div>
      </section>
    );
  }

  const activeCoord = hoverIndex !== null && coordinates[hoverIndex] ? coordinates[hoverIndex] : null;
  const activePoint = activeCoord ? activeCoord.point : sortedPoints[sortedPoints.length - 1];
  const yMid = (yMax + yMin) / 2;
  const pnlNum = parseFloat(activePoint.total_pnl);

  return (
    <section className={`${sectionStyles.panel} ${className}`.trim()}>
      <div className={styles.chartHeaderRow}>
        <div className={styles.chartHeadlineGroup}>
          <div className={styles.chartEyebrow}>{title}</div>
          <div className={styles.chartPrimaryRow}>
            <span className={styles.chartPrimaryVal}>
              {currency} {parseFloat(activePoint.market_value).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
            <span className={styles.chartMetaInline}>
              Invested: {currency} {parseFloat(activePoint.invested_capital).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
            <span
              className={`${styles.chartMetaInline} ${
                pnlNum >= 0 ? styles.textPositive : styles.textNegative
              }`.trim()}
            >
              P/L: {pnlNum >= 0 ? '+' : ''}
              {currency} {pnlNum.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
            </span>
          </div>
          <div className={styles.chartMetaInline}>{activePoint.date}</div>
        </div>

        <div className={styles.chartLegendRow}>
          <span className={styles.legendItem}>
            <span className={styles.legendDot} style={{ backgroundColor: '#10b981' }} aria-hidden="true" />
            <span>Market Value</span>
          </span>
          <span className={styles.legendItem}>
            <span className={styles.legendDot} style={{ backgroundColor: '#3b82f6' }} aria-hidden="true" />
            <span>Invested Capital</span>
          </span>
        </div>
      </div>

      {/* Chart Canvas with Left-Aligned Y-Axis */}
      <div className={styles.chartCanvasWrap}>
        <div aria-label="Chart Y-axis scale" className={styles.yAxisLeft}>
          <span>{formatAxisCurrency(yMax, currency)}</span>
          <span>{formatAxisCurrency(yMid, currency)}</span>
          <span>{formatAxisCurrency(yMin, currency)}</span>
        </div>

        <div className={styles.svgPlotArea}>
          <svg
            viewBox="0 0 800 180"
            preserveAspectRatio="none"
            className="w-full h-full select-none cursor-crosshair"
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
                <stop offset="0%" stopColor="#10b981" stopOpacity="0.22" />
                <stop offset="100%" stopColor="#10b981" stopOpacity="0.0" />
              </linearGradient>
            </defs>

            <line x1="0" y1="12" x2="800" y2="12" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
            <line x1="0" y1="90" x2="800" y2="90" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
            <line x1="0" y1="168" x2="800" y2="168" stroke="currentColor" strokeOpacity="0.1" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />

            <path d={areaVal} fill={`url(#${gradientId})`} />
            <path d={pathCap} fill="none" stroke="#3b82f6" strokeWidth="1.75" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
            <path d={pathVal} fill="none" stroke="#10b981" strokeWidth="2.25" vectorEffect="non-scaling-stroke" />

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

          {activeCoord && (
            <>
              <span
                aria-hidden="true"
                className="pointer-events-none absolute w-2.5 h-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white bg-emerald-500"
                style={{
                  left: `${(activeCoord.x / 800) * 100}%`,
                  top: `${(activeCoord.yVal / 180) * 100}%`,
                }}
              />
              <span
                aria-hidden="true"
                className="pointer-events-none absolute w-2 h-2 -translate-x-1/2 -translate-y-1/2 rounded-full border border-white bg-blue-500"
                style={{
                  left: `${(activeCoord.x / 800) * 100}%`,
                  top: `${(activeCoord.yCap / 180) * 100}%`,
                }}
              />
            </>
          )}
        </div>
      </div>

      <div className={styles.chartFooterDates}>
        <span>{sortedPoints[0].date}</span>
        <span>{sortedPoints[sortedPoints.length - 1].date}</span>
      </div>
    </section>
  );
});
