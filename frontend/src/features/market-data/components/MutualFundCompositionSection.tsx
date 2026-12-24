import React, { useMemo, useState } from 'react';
import { MutualFundComposition } from '../types';
import { Button } from '@/shared/ui/Button';
import styles from './MutualFundCompositionSection.module.css';

interface MutualFundCompositionSectionProps {
  composition: MutualFundComposition | null | undefined;
}

const ASSET_COLORS: Record<string, string> = {
  Equity: '#0ea5e9',
  Debt: '#10b981',
  'Cash & Equivalents': '#f59e0b',
  Other: '#8b5cf6',
};

const ASSET_FILTER_LABELS: Array<{ key: 'ALL' | 'EQUITY' | 'DEBT' | 'CASH' | 'OTHER'; label: string }> = [
  { key: 'ALL', label: 'All Components' },
  { key: 'EQUITY', label: 'Equity' },
  { key: 'DEBT', label: 'Debt' },
  { key: 'CASH', label: 'Cash & Equivalents' },
  { key: 'OTHER', label: 'Other' },
];

const DEFAULT_VISIBLE_HOLDINGS = 15;

export const MutualFundCompositionSection: React.FC<MutualFundCompositionSectionProps> = ({ composition }) => {
  const [assetFilter, setAssetFilter] = useState<'ALL' | 'EQUITY' | 'DEBT' | 'CASH' | 'OTHER'>('ALL');
  const [componentSearch, setComponentSearch] = useState('');
  const [showAllHoldings, setShowAllHoldings] = useState(false);

  const holdings = composition?.holdings ?? [];
  const assetAllocation = composition?.asset_allocation ?? [];
  const sectorAllocation = composition?.sector_allocation ?? [];

  const countsByType = useMemo(() => {
    const counts: Record<string, number> = { ALL: holdings.length, EQUITY: 0, DEBT: 0, CASH: 0, OTHER: 0 };
    for (const h of holdings) {
      const code = h.asset_type in counts ? h.asset_type : 'OTHER';
      counts[code] += 1;
    }
    return counts;
  }, [holdings]);

  const filteredHoldings = useMemo(() => {
    const q = componentSearch.trim().toLowerCase();
    return holdings.filter((h) => {
      const matchesType = assetFilter === 'ALL' || h.asset_type === assetFilter;
      if (!matchesType) return false;
      if (!q) return true;
      return (
        h.name.toLowerCase().includes(q) ||
        (h.sector && h.sector.toLowerCase().includes(q)) ||
        h.instrument_type.toLowerCase().includes(q)
      );
    });
  }, [holdings, assetFilter, componentSearch]);

  if (!composition || (holdings.length === 0 && assetAllocation.length === 0 && sectorAllocation.length === 0)) {
    return (
      <section className={styles.sectionCard} aria-label="Mutual Fund Composition">
        <h2 className={styles.heading}>Fund Composition & Components</h2>
        <p className="text-xs text-[var(--color-text-muted)] m-0">
          Portfolio composition and underlying component holdings have not been published for this scheme yet.
        </p>
      </section>
    );
  }

  const maxSectorPct = Math.max(...sectorAllocation.map((s) => s.percentage), 1);
  const maxHoldingPct = Math.max(...holdings.map((h) => h.percentage), 1);
  const hasMarketValue = filteredHoldings.some((h) => h.market_value_cr != null);
  const displayedHoldings = showAllHoldings ? filteredHoldings : filteredHoldings.slice(0, DEFAULT_VISIBLE_HOLDINGS);

  const profileMetrics = [
    composition.fund_house ? { label: 'Fund House', value: composition.fund_house } : null,
    composition.category || composition.sub_category
      ? {
          label: 'Category',
          value: [composition.category, composition.sub_category].filter(Boolean).join(' · '),
        }
      : null,
    composition.aum_cr != null
      ? { label: 'AUM', value: `₹${Number(composition.aum_cr).toLocaleString('en-IN')} Cr` }
      : null,
    composition.expense_ratio_pct != null
      ? { label: 'Expense Ratio', value: `${composition.expense_ratio_pct}%` }
      : null,
    composition.benchmark ? { label: 'Benchmark', value: composition.benchmark } : null,
    composition.risk_level ? { label: 'Risk Profile', value: composition.risk_level } : null,
    composition.fund_manager ? { label: 'Fund Manager', value: composition.fund_manager } : null,
  ].filter(Boolean) as Array<{ label: string; value: string }>;

  return (
    <>
      <section className={styles.sectionCard} aria-label="Mutual Fund Composition">
        <div className={styles.headerRow}>
          <h2 className={styles.heading}>Fund Composition</h2>
          {composition.as_of_date && (
            <span className={styles.metaPill}>Portfolio as of {composition.as_of_date}</span>
          )}
        </div>

        {profileMetrics.length > 0 && (
          <div className={styles.profileGrid}>
            {profileMetrics.map((m) => (
              <div key={m.label} className={styles.profileItem}>
                <span className={styles.profileLabel}>{m.label}</span>
                <span className={styles.profileValue}>{m.value}</span>
              </div>
            ))}
          </div>
        )}

        <div className={styles.compositionGrid}>
          {assetAllocation.length > 0 && (
            <div className={styles.subBlock}>
              <h3 className={styles.subTitle}>Asset Mix</h3>
              <div
                className={styles.stackedBar}
                role="img"
                aria-label={`Asset mix: ${assetAllocation.map((a) => `${a.name} ${a.percentage}%`).join(', ')}`}
              >
                {assetAllocation.map((item) => (
                  <div
                    key={item.name}
                    className={styles.stackedSegment}
                    style={{
                      width: `${Math.max(item.percentage, 1)}%`,
                      backgroundColor: ASSET_COLORS[item.name] ?? '#64748b',
                    }}
                    title={`${item.name}: ${item.percentage.toFixed(2)}%`}
                  />
                ))}
              </div>
              <div className={styles.legendList}>
                {assetAllocation.map((item) => (
                  <div key={item.name} className={styles.legendItem}>
                    <span
                      className={styles.legendDot}
                      style={{ backgroundColor: ASSET_COLORS[item.name] ?? '#64748b' }}
                    />
                    <span>{item.name}</span>
                    <strong>{item.percentage.toFixed(2)}%</strong>
                  </div>
                ))}
              </div>
            </div>
          )}

          {sectorAllocation.length > 0 && (
            <div className={styles.subBlock}>
              <h3 className={styles.subTitle}>Sector Composition</h3>
              <div className={styles.sectorList}>
                {sectorAllocation.slice(0, 8).map((sec) => (
                  <div key={sec.name} className={styles.sectorRow}>
                    <div className={styles.sectorTop}>
                      <span className={styles.sectorName}>{sec.name}</span>
                      <span className={styles.sectorPct}>{sec.percentage.toFixed(2)}%</span>
                    </div>
                    <div className={styles.sectorTrack}>
                      <div
                        className={styles.sectorFill}
                        style={{ width: `${Math.min(100, (sec.percentage / maxSectorPct) * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>

      {holdings.length > 0 && (
        <section className={styles.sectionCard} aria-label="Fund Components & Holdings">
          <div className={styles.headerRow}>
            <h2 className={styles.heading}>Fund Components & Underlying Holdings</h2>
            <span className={styles.metaPill}>{composition.total_holdings ?? holdings.length} components</span>
          </div>

          <div className={styles.filterRow}>
            <div className={styles.filterPills} role="group" aria-label="Filter holdings by component type">
              {ASSET_FILTER_LABELS.filter((opt) => opt.key === 'ALL' || countsByType[opt.key] > 0).map((opt) => (
                <button
                  key={opt.key}
                  type="button"
                  onClick={() => {
                    setAssetFilter(opt.key);
                    setShowAllHoldings(false);
                  }}
                  className={`${styles.filterPill} ${
                    assetFilter === opt.key ? styles.filterPillActive : ''
                  }`.trim()}
                >
                  {opt.label} ({countsByType[opt.key]})
                </button>
              ))}
            </div>

            {holdings.length > 10 && (
              <input
                type="search"
                value={componentSearch}
                onChange={(e) => {
                  setComponentSearch(e.target.value);
                  setShowAllHoldings(false);
                }}
                placeholder="Search components or sectors..."
                aria-label="Search fund components"
                className={styles.componentSearch}
              />
            )}
          </div>

          {displayedHoldings.length === 0 ? (
            <p className="text-xs text-[var(--color-text-muted)] m-0">
              No matching components in this scheme.
            </p>
          ) : (
            <div className={styles.tableWrap}>
              <table className={styles.holdingsTable}>
                <thead>
                  <tr>
                    <th>Component</th>
                    <th>Type</th>
                    <th>Sector / Rating</th>
                    {hasMarketValue && <th className={styles.thRight}>Value</th>}
                    <th className={styles.thRight}>Allocation</th>
                  </tr>
                </thead>
                <tbody>
                  {displayedHoldings.map((h, idx) => (
                    <tr key={`${h.name}-${h.asset_type}-${idx}`}>
                      <td>
                        <div className={styles.holdingName}>{h.name}</div>
                        <div className={styles.holdingMeta}>{h.instrument_type}</div>
                      </td>
                      <td>
                        <span className={styles.typeBadge}>{h.asset_type}</span>
                      </td>
                      <td className="text-[var(--color-text-secondary)]">
                        {h.sector || h.rating || '—'}
                      </td>
                      {hasMarketValue && (
                        <td className={styles.tdRight}>
                          {h.market_value_cr != null ? `₹${h.market_value_cr.toLocaleString('en-IN')} Cr` : '—'}
                        </td>
                      )}
                      <td className={styles.tdRight}>
                        <div className={styles.weightWrap}>
                          <div className={styles.weightMiniBar} aria-hidden="true">
                            <div
                              className={styles.weightMiniFill}
                              style={{ width: `${Math.min(100, (h.percentage / maxHoldingPct) * 100)}%` }}
                            />
                          </div>
                          <span>{h.percentage.toFixed(2)}%</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {filteredHoldings.length > DEFAULT_VISIBLE_HOLDINGS && (
            <div className={styles.toggleRow}>
              <Button
                size="sm"
                variant="outline"
                onClick={() => setShowAllHoldings((prev) => !prev)}
              >
                {showAllHoldings
                  ? `Show top ${DEFAULT_VISIBLE_HOLDINGS}`
                  : `Show all ${filteredHoldings.length} components`}
              </Button>
            </div>
          )}
        </section>
      )}
    </>
  );
};
