import React, { useEffect, useMemo, useRef, useState } from 'react';
import { NormalizedPoint } from '../types';
import sectionStyles from '@/features/dashboard/components/DashboardSection.module.css';
import styles from '../pages/AnalyticsPage.module.css';

interface BenchmarkComparisonChartProps {
  points: NormalizedPoint[];
  benchmarkSymbol: string;
  targetName?: string;
  excessReturnPct: string;
  className?: string;
}

const formatReturnPct = (val: number): string => {
  if (!Number.isFinite(val)) return '—';
  const sign = val > 0 ? '+' : '';
  return `${sign}${val.toFixed(1)}%`;
};

export const BenchmarkComparisonChart: React.FC<BenchmarkComparisonChartProps> = React.memo(({
  points,
  benchmarkSymbol,
  targetName = 'Portfolio',
  excessReturnPct,
  className = '',
}) => {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const hoverRafRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (hoverRafRef.current !== null) cancelAnimationFrame(hoverRafRef.current);
    };
  }, []);

  const sortedPoints = useMemo(() => {
    return [...points].sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime());
  }, [points]);

  const { coordinates, pathTarget, pathBench, yMinPct, yMaxPct, zeroLineY } = useMemo(() => {
    if (sortedPoints.length === 0) {
      return { coordinates: [], pathTarget: '', pathBench: '', yMinPct: 0, yMaxPct: 0, zeroLineY: 90 };
    }

    const tReturns = sortedPoints.map((p) => parseFloat(p.target_value) - 100);
    const bReturns = sortedPoints.map((p) => parseFloat(p.benchmark_value) - 100);
    const all = [...tReturns, ...bReturns, 0];

    const rawMin = Math.min(...all);
    const rawMax = Math.max(...all);
    const padSpan = Math.max((rawMax - rawMin) * 0.08, 1);
    const min = rawMin - padSpan;
    const max = rawMax + padSpan;
    const range = max - min || 1;

    const width = 800;
    const height = 180;
    const padX = 8;
    const padY = 12;

    const toY = (pctVal: number) =>
      height - padY - ((pctVal - min) / range) * (height - 2 * padY);

    const coords = sortedPoints.map((pt, idx) => {
      const x = padX + (idx / Math.max(1, sortedPoints.length - 1)) * (width - 2 * padX);
      const tPct = parseFloat(pt.target_value) - 100;
      const bPct = parseFloat(pt.benchmark_value) - 100;
      return {
        x,
        yTarget: toY(tPct),
        yBench: toY(bPct),
        tPct,
        bPct,
        point: pt,
      };
    });

    const targetLine = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.yTarget.toFixed(1)}`).join(' ');
    const benchLine = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.yBench.toFixed(1)}`).join(' ');

    return {
      coordinates: coords,
      pathTarget: targetLine,
      pathBench: benchLine,
      yMinPct: min,
      yMaxPct: max,
      zeroLineY: toY(0),
    };
  }, [sortedPoints]);

  if (sortedPoints.length === 0) {
    return (
      <div className={`${sectionStyles.stateCompact} ${className}`.trim()}>
        <div className={sectionStyles.stateDesc}>No benchmark comparison data for this range.</div>
      </div>
    );
  }

  const activeCoord = hoverIndex !== null && coordinates[hoverIndex] ? coordinates[hoverIndex] : null;
  const activeEntry = activeCoord || coordinates[coordinates.length - 1];
  const yMidPct = (yMaxPct + yMinPct) / 2;

  const excessNum = parseFloat(excessReturnPct);
  const isExcessPositive = excessNum >= 0;

  return (
    <div className={className}>
      <div className={styles.chartHeaderRow}>
        <div className={styles.chartHeadlineGroup}>
          <div className={styles.chartEyebrow}>
            % Return vs {benchmarkSymbol}
          </div>
          <div className={styles.chartPrimaryRow}>
            <span
              className={`${styles.chartPrimaryVal} ${
                activeEntry.tPct >= 0 ? styles.textPositive : styles.textNegative
              }`.trim()}
            >
              {activeEntry.tPct >= 0 ? '+' : ''}
              {activeEntry.tPct.toFixed(2)}%
            </span>
            <span className={styles.chartMetaInline}>
              {benchmarkSymbol}: {activeEntry.bPct >= 0 ? '+' : ''}
              {activeEntry.bPct.toFixed(2)}%
            </span>
            <span
              className={`${styles.excessBadge} ${
                isExcessPositive ? styles.excessPositive : styles.excessNegative
              }`.trim()}
            >
              Diff: {excessNum >= 0 ? `+${excessReturnPct}%` : `${excessReturnPct}%`}
            </span>
          </div>
          <div className={styles.chartMetaInline}>{activeEntry.point.date}</div>
        </div>

        <div className={styles.chartLegendRow}>
          <span className={styles.legendItem}>
            <span className={styles.legendDot} style={{ backgroundColor: '#10b981' }} aria-hidden="true" />
            <span>{targetName}</span>
          </span>
          <span className={styles.legendItem}>
            <span className={styles.legendDot} style={{ backgroundColor: '#f59e0b' }} aria-hidden="true" />
            <span>{benchmarkSymbol}</span>
          </span>
        </div>
      </div>

      {/* Chart Canvas with Left-Aligned Y-Axis */}
      <div className={styles.chartCanvasWrap}>
        <div aria-label="Benchmark Y-axis return scale" className={styles.yAxisLeft}>
          <span>{formatReturnPct(yMaxPct)}</span>
          <span>{formatReturnPct(yMidPct)}</span>
          <span>{formatReturnPct(yMinPct)}</span>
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
            <line x1="0" y1="12" x2="800" y2="12" stroke="currentColor" strokeOpacity="0.08" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />
            <line x1="0" y1={zeroLineY} x2="800" y2={zeroLineY} stroke="currentColor" strokeOpacity="0.22" strokeDasharray="3 3" vectorEffect="non-scaling-stroke" />
            <line x1="0" y1="168" x2="800" y2="168" stroke="currentColor" strokeOpacity="0.08" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />

            <path d={pathBench} fill="none" stroke="#f59e0b" strokeWidth="1.75" strokeDasharray="3 3" vectorEffect="non-scaling-stroke" />
            <path d={pathTarget} fill="none" stroke="#10b981" strokeWidth="2.25" vectorEffect="non-scaling-stroke" />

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
                  top: `${(activeCoord.yTarget / 180) * 100}%`,
                }}
              />
              <span
                aria-hidden="true"
                className="pointer-events-none absolute w-2 h-2 -translate-x-1/2 -translate-y-1/2 rounded-full border border-white bg-amber-500"
                style={{
                  left: `${(activeCoord.x / 800) * 100}%`,
                  top: `${(activeCoord.yBench / 180) * 100}%`,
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
    </div>
  );
});
