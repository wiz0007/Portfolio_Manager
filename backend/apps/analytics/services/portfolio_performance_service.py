import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Tuple

from django.utils import timezone

from apps.analytics.services.financial_math import (
    CashFlow,
    FinancialMathEngine,
    quantize_currency,
)
from apps.analytics.services.fx_service import FXConversionService
from apps.analytics.services.investment_performance_service import (
    InvestmentPerformanceResult,
    InvestmentPerformanceService,
)
from apps.assets.models.investment import Investment
from apps.market_data.services.history_service import MARKET_TZ
from apps.portfolios.models import Portfolio

logger = logging.getLogger(__name__)


@dataclass
class PortfolioTimeSeriesPoint:
    date: str
    market_value: Decimal
    invested_capital: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    total_pnl: Decimal
    net_cash_flow_on_date: Decimal
    twr_cumulative_pct: Optional[Decimal] = None
    is_complete: bool = True
    expected_holdings_count: int = 0
    valued_holdings_count: int = 0
    missing_holdings_count: int = 0
    stale_holdings_count: int = 0
    missing_fx_count: int = 0


@dataclass
class PeriodGrowth:
    amount: Optional[Decimal]
    pct: Optional[Decimal]
    start_date: Optional[str]
    is_partial_period: bool = False


@dataclass
class PortfolioPerformanceResult:
    portfolio_id: str
    portfolio_name: str
    currency: str
    current_value: Decimal
    total_invested_capital: Decimal
    current_cost_basis: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    total_pnl: Decimal
    absolute_return_pct: Optional[Decimal]
    cagr_pct: Optional[Decimal]
    xirr_pct: Optional[Decimal]
    xirr_status: str
    twr_pct: Optional[Decimal]
    active_holdings_count: int
    closed_holdings_count: int
    started_investing_at: Optional[str] = None
    weekly_growth: Optional[PeriodGrowth] = None
    monthly_growth: Optional[PeriodGrowth] = None
    annual_growth: Optional[PeriodGrowth] = None
    overall_growth: Optional[PeriodGrowth] = None
    history: List[PortfolioTimeSeriesPoint] = field(default_factory=list)
    holdings_summary: List[Dict[str, Any]] = field(default_factory=list)
    data_completeness: Dict[str, Any] = field(default_factory=dict)


@dataclass
class UserAnalyticsOverviewResult:
    currency: str
    portfolio_count: int
    current_value: Decimal
    total_invested_capital: Decimal
    current_cost_basis: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    total_pnl: Decimal
    absolute_return_pct: Optional[Decimal]
    xirr_pct: Optional[Decimal]
    xirr_status: str
    twr_pct: Optional[Decimal]
    active_holdings_count: int
    closed_holdings_count: int
    started_investing_at: Optional[str] = None
    weekly_growth: Optional[PeriodGrowth] = None
    monthly_growth: Optional[PeriodGrowth] = None
    annual_growth: Optional[PeriodGrowth] = None
    overall_growth: Optional[PeriodGrowth] = None
    history: List[PortfolioTimeSeriesPoint] = field(default_factory=list)
    portfolios: List[Dict[str, Any]] = field(default_factory=list)
    data_completeness: Dict[str, Any] = field(default_factory=dict)


class PortfolioPerformanceService:
    """Aggregates multi-holding portfolio performance, reconstructing historical
    portfolio values, capital contributions, and money-weighted returns (XIRR).
    Ensures that unvalued holdings yield honest partial completeness metadata.
    """

    @staticmethod
    def _compute_twr_series(
        history_map: Dict[str, Dict[str, Any]],
        cash_flows: List[CashFlow],
        resolved_end: date,
    ) -> List[PortfolioTimeSeriesPoint]:
        for cf in cash_flows:
            d_str = cf.flow_date.isoformat()
            if d_str in history_map and cf.flow_date != resolved_end:
                history_map[d_str]['net_cash_flow_on_date'] += cf.amount

        sorted_dates = sorted(history_map.keys())
        cum_twr = Decimal('1.0000')
        prev_val = Decimal('0.00')

        sorted_points: List[PortfolioTimeSeriesPoint] = []
        for d_str in sorted_dates:
            v = history_map[d_str]
            curr_val = v['market_value']
            flow = v['net_cash_flow_on_date']
            ext_deposit = -flow

            daily_twr = Decimal('0.0000')
            if prev_val > Decimal('0.00'):
                sub_r = (curr_val - ext_deposit - prev_val) / prev_val
                cum_twr = cum_twr * (Decimal('1.0') + sub_r)
                daily_twr = ((cum_twr - Decimal('1.0')) * Decimal('100.0')).quantize(Decimal('0.01'))

            prev_val = curr_val
            is_point_complete = (v['missing_holdings'] == 0 and v['missing_fx_holdings'] == 0)

            sorted_points.append(
                PortfolioTimeSeriesPoint(
                    date=d_str,
                    market_value=quantize_currency(v['market_value']),
                    invested_capital=quantize_currency(v['invested_capital']),
                    realized_pnl=quantize_currency(v['realized_pnl']),
                    unrealized_pnl=quantize_currency(v['unrealized_pnl']),
                    total_pnl=quantize_currency(v['total_pnl']),
                    net_cash_flow_on_date=quantize_currency(v['net_cash_flow_on_date']),
                    twr_cumulative_pct=daily_twr,
                    is_complete=is_point_complete,
                    expected_holdings_count=v['expected_holdings'],
                    valued_holdings_count=v['valued_holdings'],
                    missing_holdings_count=v['missing_holdings'],
                    stale_holdings_count=v['stale_holdings'],
                    missing_fx_count=v['missing_fx_holdings'],
                )
            )
        return sorted_points

    @staticmethod
    def _compute_period_growth(
        points: List[PortfolioTimeSeriesPoint],
        resolved_end: date,
        days: int,
    ) -> PeriodGrowth:
        active_points = [
            pt for pt in points
            if pt.market_value > Decimal('0.00') or pt.invested_capital > Decimal('0.00')
        ]
        if not active_points:
            return PeriodGrowth(
                amount=Decimal('0.00'),
                pct=None,
                start_date=None,
                is_partial_period=False,
            )

        first_active = active_points[0]
        end_pt = points[-1]
        target_start_str = (resolved_end - timedelta(days=days)).isoformat()

        if target_start_str < first_active.date:
            # Portfolio started inside this lookback window: return full P&L since first active day
            amount = quantize_currency(end_pt.total_pnl)
            twr_end = end_pt.twr_cumulative_pct or Decimal('0.00')
            if twr_end != Decimal('0.00'):
                pct = twr_end.quantize(Decimal('0.01'))
            elif end_pt.invested_capital > Decimal('0.00'):
                pct = ((amount / end_pt.invested_capital) * Decimal('100.0')).quantize(Decimal('0.01'))
            else:
                pct = Decimal('0.00')
            return PeriodGrowth(
                amount=amount,
                pct=pct,
                start_date=first_active.date,
                is_partial_period=(first_active.date != target_start_str),
            )

        # Find exact date or nearest prior date on/before target_start_str
        start_pt = first_active
        for pt in points:
            if pt.date <= target_start_str:
                start_pt = pt
            else:
                break

        amount = quantize_currency(end_pt.total_pnl - start_pt.total_pnl)
        r_start = (start_pt.twr_cumulative_pct or Decimal('0.00')) / Decimal('100.0')
        r_end = (end_pt.twr_cumulative_pct or Decimal('0.00')) / Decimal('100.0')
        denom = Decimal('1.0') + r_start
        if denom > Decimal('0.00'):
            pct = ((((Decimal('1.0') + r_end) / denom) - Decimal('1.0')) * Decimal('100.0')).quantize(Decimal('0.01'))
        elif start_pt.market_value > Decimal('0.00'):
            pct = ((amount / start_pt.market_value) * Decimal('100.0')).quantize(Decimal('0.01'))
        else:
            pct = Decimal('0.00')

        return PeriodGrowth(
            amount=amount,
            pct=pct,
            start_date=start_pt.date,
            is_partial_period=False,
        )

    @classmethod
    def _compute_portfolio_bundle(
        cls,
        portfolio: Portfolio,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> Tuple[PortfolioPerformanceResult, List[CashFlow], List[PortfolioTimeSeriesPoint]]:
        today = timezone.now().astimezone(MARKET_TZ).date()
        resolved_end = min(end_date or today, today)
        annual_lookback = resolved_end - timedelta(days=365)
        fetch_start = min(start_date, annual_lookback) if start_date else None

        # Retrieve visible investments for this portfolio
        investments = list(
            Investment.objects.filter(portfolio=portfolio, is_visible=True)
            .select_related('instrument')
        )

        holding_results: List[InvestmentPerformanceResult] = []
        earliest_start: Optional[date] = None
        for inv in investments:
            if inv.acquisition_date and (earliest_start is None or inv.acquisition_date < earliest_start):
                earliest_start = inv.acquisition_date
            res = InvestmentPerformanceService.get_investment_performance(
                investment=inv,
                start_date=fetch_start,
                end_date=resolved_end,
            )
            holding_results.append(res)

        total_curr_val = Decimal('0.00')
        total_inv_capital = Decimal('0.00')
        total_cost_basis = Decimal('0.00')
        total_realized = Decimal('0.00')
        total_unrealized = Decimal('0.00')
        total_pnl = Decimal('0.00')

        active_count = 0
        closed_count = 0
        unvalued_count = 0

        portfolio_cash_flows: List[CashFlow] = []
        holdings_summary: List[Dict[str, Any]] = []
        earliest_start: Optional[date] = None
        fx_warnings: List[str] = []
        four_places = Decimal('0.0001')

        flow_dates = [
            date.fromisoformat(entry['date'])
            for hr in holding_results
            for entry in hr.timeline
        ]
        min_fx_candidates = [resolved_end - timedelta(days=365)]
        if earliest_start is not None:
            min_fx_candidates.append(earliest_start)
        if start_date is not None:
            min_fx_candidates.append(start_date)
        if flow_dates:
            min_fx_candidates.append(min(flow_dates))
        fx_min_date = max(min(min_fx_candidates), resolved_end - timedelta(days=365 * 5))
        if flow_dates:
            fx_min_date = min(fx_min_date, min(flow_dates))

        foreign_currencies = {
            hr.currency
            for hr in holding_results
            if hr.currency and hr.currency != portfolio.base_currency
        }
        rate_lookup = FXConversionService.build_rate_lookup(
            currencies=foreign_currencies,
            to_currency=portfolio.base_currency,
            start_date=fx_min_date,
            end_date=resolved_end,
        )

        def _conv_holding_amount(amount: Decimal, src_curr: str, ref_d: date) -> Tuple[Optional[Decimal], str]:
            if src_curr == portfolio.base_currency:
                return amount, 'SAME_CURRENCY'
            rate, st = rate_lookup(src_curr, ref_d)
            if rate is None:
                return None, 'MISSING'
            return (amount * rate).quantize(four_places, rounding=ROUND_HALF_UP), st

        for hr in holding_results:
            is_active = hr.current_quantity > Decimal('0') or (hr.current_market_value or Decimal('0')) > Decimal('0')
            if is_active:
                active_count += 1
            else:
                closed_count += 1

            if is_active and hr.current_market_value is None:
                unvalued_count += 1

            # Convert holding amounts to portfolio base currency if currency differs
            raw_curr_val = hr.current_market_value or Decimal('0.00')
            raw_cost_basis = hr.current_cost_basis
            raw_realized = hr.realized_pnl
            raw_unrealized = hr.unrealized_pnl or Decimal('0.00')
            raw_total_pnl = hr.total_pnl or hr.realized_pnl
            raw_inv_capital = hr.initial_invested_capital

            c_val = raw_curr_val
            c_cost = raw_cost_basis
            c_realized = raw_realized
            c_unrealized = raw_unrealized
            c_total_pnl = raw_total_pnl
            c_inv_capital = raw_inv_capital

            if hr.currency != portfolio.base_currency:
                conv_val, s_val = _conv_holding_amount(raw_curr_val, hr.currency, resolved_end)
                conv_cost, s_cost = _conv_holding_amount(raw_cost_basis, hr.currency, resolved_end)
                conv_realized, s_realized = _conv_holding_amount(raw_realized, hr.currency, resolved_end)
                conv_unrealized, s_unrealized = _conv_holding_amount(raw_unrealized, hr.currency, resolved_end)
                conv_total_pnl, s_total = _conv_holding_amount(raw_total_pnl, hr.currency, resolved_end)
                conv_inv_capital, s_inv = _conv_holding_amount(raw_inv_capital, hr.currency, resolved_end)

                if any(s == 'MISSING' or v is None for s, v in [
                    (s_val, conv_val), (s_cost, conv_cost), (s_realized, conv_realized),
                    (s_unrealized, conv_unrealized), (s_total, conv_total_pnl), (s_inv, conv_inv_capital)
                ]):
                    fx_warnings.append(f"Missing FX rate for {hr.currency} -> {portfolio.base_currency} as of {resolved_end}")

                c_val = conv_val if conv_val is not None else Decimal('0.00')
                c_cost = conv_cost if conv_cost is not None else Decimal('0.00')
                c_realized = conv_realized if conv_realized is not None else Decimal('0.00')
                c_unrealized = conv_unrealized if conv_unrealized is not None else Decimal('0.00')
                c_total_pnl = conv_total_pnl if conv_total_pnl is not None else Decimal('0.00')
                c_inv_capital = conv_inv_capital if conv_inv_capital is not None else Decimal('0.00')

            total_curr_val += c_val
            total_inv_capital += c_inv_capital
            total_cost_basis += c_cost
            total_realized += c_realized
            total_unrealized += c_unrealized
            total_pnl += c_total_pnl

            # Collect timeline cash flows
            for entry in hr.timeline:
                flow_d = date.fromisoformat(entry['date'])
                if flow_d <= resolved_end:
                    if earliest_start is None or flow_d < earliest_start:
                        earliest_start = flow_d
                    net_cf = Decimal(entry['net_cash_flow'])
                    if hr.currency != portfolio.base_currency:
                        conv_cf, _ = _conv_holding_amount(net_cf, hr.currency, flow_d)
                        if conv_cf is not None:
                            net_cf = conv_cf
                        else:
                            fx_warnings.append(f"Missing FX rate for {hr.currency} -> {portfolio.base_currency} on flow {flow_d}")
                    portfolio_cash_flows.append(CashFlow(flow_d, net_cf))

            holdings_summary.append({
                'investment_id': hr.investment_id,
                'current_quantity': str(hr.current_quantity),
                'cost_basis': str(quantize_currency(c_cost)),
                'market_value': str(quantize_currency(c_val)),
                'realized_pnl': str(quantize_currency(c_realized)),
                'unrealized_pnl': str(quantize_currency(c_unrealized)),
                'total_pnl': str(quantize_currency(c_total_pnl)),
                'absolute_return_pct': str(hr.absolute_return_pct) if hr.absolute_return_pct is not None else None,
                'xirr_pct': str(hr.xirr_pct) if hr.xirr_pct is not None else None,
                'is_active': is_active,
                'is_valued': hr.current_market_value is not None,
                'original_currency': hr.currency,
            })

        for inv_res in holding_results:
            if inv_res.first_transaction_date:
                f_d = date.fromisoformat(inv_res.first_transaction_date)
                if earliest_start is None or f_d < earliest_start:
                    earliest_start = f_d

        # Add terminal valuation flow for portfolio XIRR
        if total_curr_val > Decimal('0') or active_count > 0:
            portfolio_cash_flows.append(CashFlow(resolved_end, total_curr_val))

        # G05: Absolute return must reflect both realized and unrealized return relative to invested capital
        p_abs_pct: Optional[Decimal] = None
        if total_inv_capital > Decimal('0.00'):
            p_abs_pct = ((total_pnl / total_inv_capital) * Decimal('100.0')).quantize(Decimal('0.01'))
        elif total_cost_basis > Decimal('0.00'):
            p_abs_pct = ((total_pnl / total_cost_basis) * Decimal('100.0')).quantize(Decimal('0.01'))

        # G06: Restrict CAGR strictly to single initial contribution portfolios
        non_terminal_inflows = [
            cf for cf in portfolio_cash_flows
            if cf.flow_date != resolved_end and cf.amount < Decimal('0.00')
        ]
        p_cagr: Optional[Decimal] = None
        if len(non_terminal_inflows) == 1 and earliest_start and total_curr_val > Decimal('0.00') and total_inv_capital > Decimal('0.00'):
            p_cagr = FinancialMathEngine.calculate_cagr(
                start_value=total_inv_capital,
                end_value=total_curr_val,
                start_date=earliest_start,
                end_date=resolved_end,
            )

        p_xirr, p_xirr_status = FinancialMathEngine.calculate_xirr(portfolio_cash_flows)

        # Merge daily time-series from all holdings over at least 365 days so period growth KPIs are complete
        history_map: Dict[str, Dict[str, Any]] = {}
        requested_start = start_date or (earliest_start or (resolved_end - timedelta(days=365)))
        if requested_start < (resolved_end - timedelta(days=365 * 5)):
            requested_start = resolved_end - timedelta(days=365 * 5)

        full_start = min(requested_start, earliest_start or annual_lookback, annual_lookback)
        if full_start < (resolved_end - timedelta(days=365 * 5)):
            full_start = resolved_end - timedelta(days=365 * 5)

        curr_d = full_start
        while curr_d <= resolved_end:
            d_str = curr_d.isoformat()
            history_map[d_str] = {
                'market_value': Decimal('0.00'),
                'invested_capital': Decimal('0.00'),
                'realized_pnl': Decimal('0.00'),
                'unrealized_pnl': Decimal('0.00'),
                'total_pnl': Decimal('0.00'),
                'net_cash_flow_on_date': Decimal('0.00'),
                'expected_holdings': 0,
                'valued_holdings': 0,
                'missing_holdings': 0,
                'stale_holdings': 0,
                'missing_fx_holdings': 0,
            }
            curr_d += timedelta(days=1)

        for hr in holding_results:
            is_foreign = (hr.currency != portfolio.base_currency)
            for pt in hr.history:
                if pt.date in history_map:
                    entry = history_map[pt.date]
                    pt_d = date.fromisoformat(pt.date)
                    val = pt.market_value
                    cost = pt.cost_basis
                    realized = pt.realized_pnl
                    unrealized = pt.unrealized_pnl or Decimal('0.00')
                    tot = pt.total_pnl or pt.realized_pnl
                    pt_fx_missing = False

                    if is_foreign:
                        if val is not None:
                            val, s_pt_val = _conv_holding_amount(val, hr.currency, pt_d)
                            if s_pt_val == 'MISSING' or val is None:
                                pt_fx_missing = True
                                val = None
<<<<<<< Updated upstream
                        cost_conv, _, _ = FXConversionService.convert_amount(
                            cost, hr.currency, portfolio.base_currency, pt_d
                        )
                        cost = cost_conv if cost_conv is not None else cost
                        realized_conv, _, _ = FXConversionService.convert_amount(
                            realized, hr.currency, portfolio.base_currency, pt_d
                        )
                        realized = realized_conv if realized_conv is not None else realized
                        if pt.unrealized_pnl is not None:
                            unrealized_conv, _, _ = FXConversionService.convert_amount(
                                unrealized, hr.currency, portfolio.base_currency, pt_d
                            )
                            unrealized = unrealized_conv if unrealized_conv is not None else unrealized
                        if pt.total_pnl is not None:
                            tot_conv, _, _ = FXConversionService.convert_amount(
                                tot, hr.currency, portfolio.base_currency, pt_d
                            )
                            tot = tot_conv if tot_conv is not None else tot
=======
                        cost_conv, s_cost = _conv_holding_amount(cost, hr.currency, pt_d)
                        if s_cost == 'MISSING' or cost_conv is None:
                            pt_fx_missing = True
                            cost = Decimal('0.00')
                        else:
                            cost = cost_conv
                        realized_conv, s_real = _conv_holding_amount(realized, hr.currency, pt_d)
                        if s_real == 'MISSING' or realized_conv is None:
                            pt_fx_missing = True
                            realized = Decimal('0.00')
                        else:
                            realized = realized_conv
                        if pt.unrealized_pnl is not None:
                            unrealized_conv, s_unr = _conv_holding_amount(unrealized, hr.currency, pt_d)
                            if s_unr == 'MISSING' or unrealized_conv is None:
                                pt_fx_missing = True
                                unrealized = Decimal('0.00')
                            else:
                                unrealized = unrealized_conv
                        if pt.total_pnl is not None:
                            tot_conv, s_tot = _conv_holding_amount(tot, hr.currency, pt_d)
                            if s_tot == 'MISSING' or tot_conv is None:
                                pt_fx_missing = True
                                tot = Decimal('0.00')
                            else:
                                tot = tot_conv
>>>>>>> Stashed changes

                    entry['expected_holdings'] += 1
                    if val is not None:
                        entry['valued_holdings'] += 1
                        entry['market_value'] += val
                    else:
                        entry['missing_holdings'] += 1

                    if pt_fx_missing:
                        entry['missing_fx_holdings'] += 1

                    entry['invested_capital'] += cost
                    entry['realized_pnl'] += realized
                    entry['unrealized_pnl'] += unrealized
                    entry['total_pnl'] += tot

        full_points = cls._compute_twr_series(history_map, portfolio_cash_flows, resolved_end)

        started_str = earliest_start.isoformat() if earliest_start else None
        weekly_g = cls._compute_period_growth(full_points, resolved_end, 7)
        monthly_g = cls._compute_period_growth(full_points, resolved_end, 30)
        annual_g = cls._compute_period_growth(full_points, resolved_end, 365)
        overall_g = PeriodGrowth(
            amount=quantize_currency(total_pnl),
            pct=p_abs_pct,
            start_date=started_str,
            is_partial_period=False,
        )

        # Slice returned history to the caller's requested window and anchor TWR within that window
        req_start_str = requested_start.isoformat()
        if full_start < requested_start:
            sliced_map = {
                k: {**v, 'net_cash_flow_on_date': Decimal('0.00')}
                for k, v in history_map.items()
                if k >= req_start_str
            }
            sorted_points = cls._compute_twr_series(sliced_map, portfolio_cash_flows, resolved_end)
        else:
            sorted_points = full_points

        final_twr = sorted_points[-1].twr_cumulative_pct if sorted_points else None

        result = PortfolioPerformanceResult(
            portfolio_id=str(portfolio.id),
            portfolio_name=portfolio.name,
            currency=portfolio.base_currency,
            current_value=quantize_currency(total_curr_val),
            total_invested_capital=quantize_currency(total_inv_capital),
            current_cost_basis=quantize_currency(total_cost_basis),
            realized_pnl=quantize_currency(total_realized),
            unrealized_pnl=quantize_currency(total_unrealized),
            total_pnl=quantize_currency(total_pnl),
            absolute_return_pct=p_abs_pct,
            cagr_pct=p_cagr,
            xirr_pct=p_xirr,
            xirr_status=p_xirr_status,
            twr_pct=final_twr,
            active_holdings_count=active_count,
            closed_holdings_count=closed_count,
            started_investing_at=started_str,
            weekly_growth=weekly_g,
            monthly_growth=monthly_g,
            annual_growth=annual_g,
            overall_growth=overall_g,
            history=sorted_points,
            holdings_summary=holdings_summary,
            data_completeness={
                'total_holdings': len(investments),
                'active_holdings': active_count,
                'unvalued_holdings': unvalued_count,
                'is_complete': (unvalued_count == 0 and len(fx_warnings) == 0),
                'has_cash_flows': bool(portfolio_cash_flows),
                'fx_warnings': fx_warnings,
            },
        )
        return result, portfolio_cash_flows, full_points

    @classmethod
    def get_portfolio_performance(
        cls,
        portfolio: Portfolio,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> PortfolioPerformanceResult:
        result, _, _ = cls._compute_portfolio_bundle(
            portfolio=portfolio,
            start_date=start_date,
            end_date=end_date,
        )
        return result

    @classmethod
    def get_user_analytics_overview(
        cls,
        user: Any,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> UserAnalyticsOverviewResult:
        today = timezone.now().astimezone(MARKET_TZ).date()
        resolved_end = min(end_date or today, today)
        portfolios = list(
            Portfolio.objects.filter(user=user, is_archived=False).order_by('created_at')
        )
        if not portfolios:
            return UserAnalyticsOverviewResult(
                currency='INR',
                portfolio_count=0,
                current_value=Decimal('0.00'),
                total_invested_capital=Decimal('0.00'),
                current_cost_basis=Decimal('0.00'),
                realized_pnl=Decimal('0.00'),
                unrealized_pnl=Decimal('0.00'),
                total_pnl=Decimal('0.00'),
                absolute_return_pct=None,
                xirr_pct=None,
                xirr_status='INSUFFICIENT_CASH_FLOWS',
                twr_pct=None,
                active_holdings_count=0,
                closed_holdings_count=0,
                started_investing_at=None,
                weekly_growth=PeriodGrowth(Decimal('0.00'), None, None, False),
                monthly_growth=PeriodGrowth(Decimal('0.00'), None, None, False),
                annual_growth=PeriodGrowth(Decimal('0.00'), None, None, False),
                overall_growth=PeriodGrowth(Decimal('0.00'), None, None, False),
                history=[],
                portfolios=[],
                data_completeness={
                    'total_holdings': 0,
                    'active_holdings': 0,
                    'unvalued_holdings': 0,
                    'is_complete': True,
                    'has_cash_flows': False,
                    'fx_warnings': [],
                },
            )

        reporting_currency = (
            'INR' if any(p.base_currency == 'INR' for p in portfolios) else portfolios[0].base_currency
        )

        total_val = Decimal('0.00')
        total_inv_capital = Decimal('0.00')
        total_cost = Decimal('0.00')
        total_realized = Decimal('0.00')
        total_unrealized = Decimal('0.00')
        total_pnl = Decimal('0.00')
        active_holdings = 0
        closed_holdings = 0
        unvalued_holdings = 0
        total_holdings = 0
        earliest_start_str: Optional[str] = None
        all_cash_flows: List[CashFlow] = []
        fx_warnings: List[str] = []
        portfolio_rows: List[Dict[str, Any]] = []
        combined_full_map: Dict[str, Dict[str, Any]] = {}

        four_places = Decimal('0.0001')
        bundles = [
            cls._compute_portfolio_bundle(portfolio=p, start_date=start_date, end_date=resolved_end)
            for p in portfolios
        ]
        overview_currencies = {
            p_res.currency
            for p_res, _, _ in bundles
            if p_res.currency and p_res.currency != reporting_currency
        }
        min_date_candidates = [resolved_end - timedelta(days=365)]
        for p_res, p_cfs, p_full_pts in bundles:
            for cf in p_cfs:
                min_date_candidates.append(cf.flow_date)
            if p_full_pts:
                min_date_candidates.append(date.fromisoformat(p_full_pts[0].date))
        overview_rate_lookup = FXConversionService.build_rate_lookup(
            currencies=overview_currencies,
            to_currency=reporting_currency,
            start_date=min(min_date_candidates),
            end_date=resolved_end,
        )

        def _conv(amount: Decimal, src_curr: str, ref_d: date) -> Decimal:
            if src_curr == reporting_currency:
                return amount
            rate, status_str = overview_rate_lookup(src_curr, ref_d)
            if status_str == 'MISSING' or rate is None:
                fx_warnings.append(f"Missing FX rate for {src_curr} -> {reporting_currency} on {ref_d}")
                return Decimal('0.00')
            return (amount * rate).quantize(four_places, rounding=ROUND_HALF_UP)

        for p_res, p_cfs, p_full_pts in bundles:
            c_val = _conv(p_res.current_value, p_res.currency, resolved_end)
            c_inv = _conv(p_res.total_invested_capital, p_res.currency, resolved_end)
            c_cost = _conv(p_res.current_cost_basis, p_res.currency, resolved_end)
            c_realized = _conv(p_res.realized_pnl, p_res.currency, resolved_end)
            c_unrealized = _conv(p_res.unrealized_pnl, p_res.currency, resolved_end)
            c_pnl = _conv(p_res.total_pnl, p_res.currency, resolved_end)

            total_val += c_val
            total_inv_capital += c_inv
            total_cost += c_cost
            total_realized += c_realized
            total_unrealized += c_unrealized
            total_pnl += c_pnl

            active_holdings += p_res.active_holdings_count
            closed_holdings += p_res.closed_holdings_count
            comp = p_res.data_completeness or {}
            total_holdings += comp.get('total_holdings', 0)
            unvalued_holdings += comp.get('unvalued_holdings', 0)
            fx_warnings.extend(comp.get('fx_warnings', []))

            if p_res.started_investing_at and (
                earliest_start_str is None or p_res.started_investing_at < earliest_start_str
            ):
                earliest_start_str = p_res.started_investing_at

            # Merge non-terminal cash flows for aggregate XIRR
            for cf in p_cfs:
                if cf.flow_date != resolved_end:
                    all_cash_flows.append(CashFlow(cf.flow_date, _conv(cf.amount, p_res.currency, cf.flow_date)))

            for pt in p_full_pts:
                pt_d = date.fromisoformat(pt.date)
                bucket = combined_full_map.setdefault(
                    pt.date,
                    {
                        'market_value': Decimal('0.00'),
                        'invested_capital': Decimal('0.00'),
                        'realized_pnl': Decimal('0.00'),
                        'unrealized_pnl': Decimal('0.00'),
                        'total_pnl': Decimal('0.00'),
                        'net_cash_flow_on_date': Decimal('0.00'),
                        'expected_holdings': 0,
                        'valued_holdings': 0,
                        'missing_holdings': 0,
                        'stale_holdings': 0,
                        'missing_fx_holdings': 0,
                    },
                )
                bucket['market_value'] += _conv(pt.market_value, p_res.currency, pt_d)
                bucket['invested_capital'] += _conv(pt.invested_capital, p_res.currency, pt_d)
                bucket['realized_pnl'] += _conv(pt.realized_pnl, p_res.currency, pt_d)
                bucket['unrealized_pnl'] += _conv(pt.unrealized_pnl, p_res.currency, pt_d)
                bucket['total_pnl'] += _conv(pt.total_pnl, p_res.currency, pt_d)
                bucket['expected_holdings'] += pt.expected_holdings_count
                bucket['valued_holdings'] += pt.valued_holdings_count
                bucket['missing_holdings'] += pt.missing_holdings_count
                bucket['stale_holdings'] += pt.stale_holdings_count
                bucket['missing_fx_holdings'] += pt.missing_fx_count

            portfolio_rows.append({
                'portfolio_id': p_res.portfolio_id,
                'portfolio_name': p_res.portfolio_name,
                'currency': p_res.currency,
                'started_investing_at': p_res.started_investing_at,
                'active_holdings_count': p_res.active_holdings_count,
                'closed_holdings_count': p_res.closed_holdings_count,
                'invested_capital': quantize_currency(p_res.current_cost_basis if p_res.current_cost_basis > 0 else p_res.total_invested_capital),
                'current_value': quantize_currency(p_res.current_value),
                'total_pnl': quantize_currency(p_res.total_pnl),
                'overall_growth_pct': p_res.absolute_return_pct,
                'weekly_growth_pct': p_res.weekly_growth.pct if p_res.weekly_growth else None,
                'weekly_growth_amount': p_res.weekly_growth.amount if p_res.weekly_growth else None,
                'monthly_growth_pct': p_res.monthly_growth.pct if p_res.monthly_growth else None,
                'annual_growth_pct': p_res.annual_growth.pct if p_res.annual_growth else None,
                'xirr_pct': p_res.xirr_pct,
            })

        if total_val > Decimal('0') or active_holdings > 0:
            all_cash_flows.append(CashFlow(resolved_end, total_val))

        abs_pct: Optional[Decimal] = None
        if total_inv_capital > Decimal('0.00'):
            abs_pct = ((total_pnl / total_inv_capital) * Decimal('100.0')).quantize(Decimal('0.01'))
        elif total_cost > Decimal('0.00'):
            abs_pct = ((total_pnl / total_cost) * Decimal('100.0')).quantize(Decimal('0.01'))

        xirr_pct, xirr_status = FinancialMathEngine.calculate_xirr(all_cash_flows)

        full_points = cls._compute_twr_series(combined_full_map, all_cash_flows, resolved_end)
        weekly_g = cls._compute_period_growth(full_points, resolved_end, 7)
        monthly_g = cls._compute_period_growth(full_points, resolved_end, 30)
        annual_g = cls._compute_period_growth(full_points, resolved_end, 365)
        overall_g = PeriodGrowth(
            amount=quantize_currency(total_pnl),
            pct=abs_pct,
            start_date=earliest_start_str,
            is_partial_period=False,
        )

        earliest_d = date.fromisoformat(earliest_start_str) if earliest_start_str else None
        req_start = start_date or (earliest_d or (resolved_end - timedelta(days=365)))
        if req_start < (resolved_end - timedelta(days=365 * 5)):
            req_start = resolved_end - timedelta(days=365 * 5)
        req_start_str = req_start.isoformat()

        if combined_full_map and min(combined_full_map.keys()) < req_start_str:
            sliced_map = {
                k: {**v, 'net_cash_flow_on_date': Decimal('0.00')}
                for k, v in combined_full_map.items()
                if k >= req_start_str
            }
            history_points = cls._compute_twr_series(sliced_map, all_cash_flows, resolved_end)
        else:
            history_points = full_points

        final_twr = history_points[-1].twr_cumulative_pct if history_points else None

        return UserAnalyticsOverviewResult(
            currency=reporting_currency,
            portfolio_count=len(portfolios),
            current_value=quantize_currency(total_val),
            total_invested_capital=quantize_currency(total_inv_capital),
            current_cost_basis=quantize_currency(total_cost),
            realized_pnl=quantize_currency(total_realized),
            unrealized_pnl=quantize_currency(total_unrealized),
            total_pnl=quantize_currency(total_pnl),
            absolute_return_pct=abs_pct,
            xirr_pct=xirr_pct,
            xirr_status=xirr_status,
            twr_pct=final_twr,
            active_holdings_count=active_holdings,
            closed_holdings_count=closed_holdings,
            started_investing_at=earliest_start_str,
            weekly_growth=weekly_g,
            monthly_growth=monthly_g,
            annual_growth=annual_g,
            overall_growth=overall_g,
            history=history_points,
            portfolios=portfolio_rows,
            data_completeness={
                'total_holdings': total_holdings,
                'active_holdings': active_holdings,
                'unvalued_holdings': unvalued_holdings,
                'is_complete': (unvalued_holdings == 0 and len(fx_warnings) == 0),
                'has_cash_flows': bool(all_cash_flows),
                'fx_warnings': list(dict.fromkeys(fx_warnings)),
            },
        )
