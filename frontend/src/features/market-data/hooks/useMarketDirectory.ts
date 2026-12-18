import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { marketDataApi } from '../api/marketDataApi';
import { AssetClassType, MarketDirectoryResponse } from '../types';

export type DirectoryAssetClass = Extract<AssetClassType, 'EQUITY' | 'MUTUAL_FUND' | 'CRYPTO' | 'INDEX'>;

interface UseMarketDirectoryParams {
  assetClass: DirectoryAssetClass;
  page: number;
  pageSize?: number;
  search?: string;
  enabled?: boolean;
}

export const useMarketDirectory = ({
  assetClass,
  page,
  pageSize = 25,
  search = '',
  enabled = true,
}: UseMarketDirectoryParams) => {
  return useQuery<MarketDirectoryResponse>({
    queryKey: ['market-directory', assetClass, page, pageSize, search.trim()],
    queryFn: () =>
      marketDataApi.getMarketDirectory({
        asset_class: assetClass,
        page,
        page_size: pageSize,
        search,
      }),
    placeholderData: keepPreviousData,
    staleTime: 2 * 60 * 1000,
    gcTime: 15 * 60 * 1000,
    enabled,
  });
};
