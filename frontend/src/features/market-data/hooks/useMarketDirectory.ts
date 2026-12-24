import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { marketDataApi } from '../api/marketDataApi';
import {
  AssetClassType,
  MarketCapFilter,
  MarketDirectoryResponse,
  MarketDirectorySort,
} from '../types';

export type DirectoryAssetClass = Extract<AssetClassType, 'EQUITY' | 'MUTUAL_FUND' | 'CRYPTO' | 'INDEX'>;

interface UseMarketDirectoryParams {
  assetClass: DirectoryAssetClass;
  page: number;
  pageSize?: number;
  search?: string;
  sort?: MarketDirectorySort;
  marketCapCategory?: MarketCapFilter;
  enabled?: boolean;
}

export const useMarketDirectory = ({
  assetClass,
  page,
  pageSize = 25,
  search = '',
  sort,
  marketCapCategory = 'ALL',
  enabled = true,
}: UseMarketDirectoryParams) => {
  return useQuery<MarketDirectoryResponse>({
    queryKey: ['market-directory', assetClass, page, pageSize, search.trim(), sort ?? 'default', marketCapCategory],
    queryFn: () =>
      marketDataApi.getMarketDirectory({
        asset_class: assetClass,
        page,
        page_size: pageSize,
        search,
        ...(sort ? { sort } : {}),
        ...(marketCapCategory && marketCapCategory !== 'ALL' ? { market_cap_category: marketCapCategory } : {}),
      }),
    placeholderData: keepPreviousData,
    staleTime: 2 * 60 * 1000,
    gcTime: 15 * 60 * 1000,
    enabled,
  });
};
