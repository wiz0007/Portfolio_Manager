export const ADMIN_CATEGORY_OPTIONS = [
  { value: '', label: 'Category: All' },
  { value: 'cash', label: 'Cash & Banking' },
  { value: 'fixed_income', label: 'Fixed Income' },
  { value: 'equity', label: 'Listed Equities' },
  { value: 'mutual_funds', label: 'Mutual Funds' },
  { value: 'gold', label: 'Gold & Metals' },
  { value: 'real_estate', label: 'Real Estate' },
  { value: 'crypto', label: 'Cryptocurrencies' },
] as const;

export const ADMIN_SUPPORTED_CURRENCIES = [
  'INR',
  'USD',
  'EUR',
  'GBP',
  'JPY',
  'AUD',
  'CAD',
  'SGD',
  'CHF',
  'AED',
] as const;

export const ADMIN_VALUATION_METHODS = [
  'MANUAL',
  'BANK_BALANCE',
  'MARKET_FEED',
  'MARKET_PRICE',
  'CONTRACTUAL',
  'CONTRACTUAL_CALCULATION',
  'NAV',
  'NAV_FEED',
  'APPRAISAL',
  'GOVERNMENT_REFERENCE',
  'USER_ESTIMATE',
] as const;

export const ADMIN_TRANSACTION_TYPES = [
  'INITIAL_PURCHASE',
  'BUY',
  'SELL',
  'DEPOSIT',
  'WITHDRAWAL',
  'DIVIDEND',
  'INTEREST',
  'FEE',
  'REVERSAL',
] as const;
