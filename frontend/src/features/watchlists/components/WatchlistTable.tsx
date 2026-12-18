import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { BellRing, ChevronRight, PlusCircle, Trash2 } from 'lucide-react';
import { WatchlistItem } from '../types';
import { PriceFreshnessBadge } from './PriceFreshnessBadge';
import styles from '../pages/WatchlistPage.module.css';

interface WatchlistTableProps {
  items: WatchlistItem[];
  onRemove: (id: string, symbol: string) => void;
  isRemoving?: string | null;
}

const CURRENCY_SYMBOLS: Record<string, string> = {
  INR: '₹',
  USD: '$',
  EUR: '€',
  GBP: '£',
};

const getCurrencySymbol = (currency?: string): string => {
  if (!currency) return '₹';
  return CURRENCY_SYMBOLS[currency.toUpperCase()] || `${currency} `;
};

const formatMovementPct = (pctStr?: string | null): { text: string; tone: 'pos' | 'neg' | 'neu' } => {
  if (!pctStr) return { text: '—', tone: 'neu' };
  const num = parseFloat(pctStr);
  if (!Number.isFinite(num)) return { text: '—', tone: 'neu' };
  if (num > 0) return { text: `+${num.toFixed(2)}%`, tone: 'pos' };
  if (num < 0) return { text: `${num.toFixed(2)}%`, tone: 'neg' };
  return { text: '0.00%', tone: 'neu' };
};

export const WatchlistTable: React.FC<WatchlistTableProps> = ({
  items,
  onRemove,
  isRemoving = null,
}) => {
  const navigate = useNavigate();

  return (
    <section className={styles.listCard} aria-label="Watchlist Instruments">
      <table className={styles.watchlistTable}>
        <thead>
          <tr>
            <th>Instrument</th>
            <th className={styles.colDesktopOnly}>Sector · Target</th>
            <th className={styles.colDesktopOnly}>Status · Actions</th>
            <th className={styles.thRight}>Price · 24H</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const inst = item.instrument;
            const md = item.market_data;
            const priceNum = md.price ? parseFloat(md.price) : null;
            const targetNum = item.target_price ? parseFloat(item.target_price) : null;
            const isRemovingThis = isRemoving === item.id;
            const currSymbol = getCurrencySymbol(inst.currency);
            const change24h = formatMovementPct(md.movement?.change_percent);

            return (
              <tr
                key={item.id}
                tabIndex={0}
                onClick={() => navigate(`/markets/${inst.id}`)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    navigate(`/markets/${inst.id}`);
                  }
                }}
                className={styles.watchlistRow}
              >
                {/* Col 1: Primary Symbol, Exchange/Asset Class & Name */}
                <td className={styles.tableCell}>
                  <div className={styles.rowTitleLine}>
                    <span className={styles.rowSymbol}>{inst.symbol}</span>
                    <span className={styles.rowExchange}>
                      {inst.exchange || inst.asset_class}
                    </span>
                  </div>
                  <div className={styles.rowName}>{inst.name}</div>

                  <div className={styles.mobileOnlyTags} onClick={(e) => e.stopPropagation()}>
                    {targetNum !== null && (
                      <span className={styles.rowTag}>
                        <BellRing className="h-2.5 w-2.5" aria-hidden="true" />
                        {currSymbol}
                        {targetNum.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                      </span>
                    )}
                    <PriceFreshnessBadge
                      status={md.status}
                      isSynthetic={md.is_synthetic}
                      effectiveAt={md.effective_at}
                    />
                    <button
                      type="button"
                      disabled={isRemovingThis}
                      onClick={() => onRemove(item.id, inst.symbol)}
                      aria-label={`Remove ${inst.symbol} from watchlist`}
                      className={`${styles.rowActionBtn} ${styles.rowActionDanger}`.trim()}
                      title="Remove from Watchlist"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </td>

                {/* Col 2 (Desktop): Sector & Configured Price Target */}
                <td className={`${styles.tableCell} ${styles.colDesktopOnly}`.trim()}>
                  <div className={styles.metricStack}>
                    <span className={styles.metricPrimary}>
                      {inst.sector || inst.exchange || inst.asset_class}
                    </span>
                    {targetNum !== null ? (
                      <span className={styles.targetInline} title="Configured Price Target">
                        <BellRing className="h-3 w-3 shrink-0" aria-hidden="true" />
                        Target: {currSymbol}
                        {targetNum.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </span>
                    ) : (
                      <span className={styles.metricSub}>{inst.asset_class}</span>
                    )}
                  </div>
                </td>

                {/* Col 3 (Desktop): Freshness Status & Row Actions */}
                <td
                  className={`${styles.tableCell} ${styles.colDesktopOnly}`.trim()}
                  onClick={(e) => e.stopPropagation()}
                >
                  <div className={styles.statusActionCluster}>
                    <PriceFreshnessBadge
                      status={md.status}
                      isSynthetic={md.is_synthetic}
                      effectiveAt={md.effective_at}
                      publishedAt={md.published_at}
                      ageSeconds={md.age_seconds}
                    />
                    <Link
                      to={`/investments/new?instrument_id=${inst.id}`}
                      className={styles.rowActionBtn}
                      title="Add to Portfolio"
                      aria-label={`Invest in ${inst.symbol}`}
                    >
                      <PlusCircle className="h-4 w-4" aria-hidden="true" />
                    </Link>
                    <button
                      type="button"
                      disabled={isRemovingThis}
                      onClick={() => onRemove(item.id, inst.symbol)}
                      className={`${styles.rowActionBtn} ${styles.rowActionDanger}`.trim()}
                      title="Remove from Watchlist"
                      aria-label={`Remove ${inst.symbol} from watchlist`}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </td>

                {/* Col 4 (Right): Latest Price, 24H % Change & Chevron */}
                <td className={styles.tableCellRight}>
                  <div className={styles.rightCluster}>
                    <div className={styles.priceChgWrap}>
                      <span className={styles.rowPrice}>
                        {priceNum !== null
                          ? `${currSymbol}${priceNum.toLocaleString('en-IN', {
                              minimumFractionDigits: 2,
                              maximumFractionDigits: priceNum < 10 ? 4 : 2,
                            })}`
                          : '—'}
                      </span>
                      <span
                        className={`${styles.rowChange} ${
                          change24h.tone === 'pos'
                            ? styles.changePositive
                            : change24h.tone === 'neg'
                              ? styles.changeNegative
                              : styles.changeNeutral
                        }`.trim()}
                      >
                        {change24h.text}
                      </span>
                    </div>
                    <ChevronRight className={styles.rowChevron} aria-hidden="true" />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
};
