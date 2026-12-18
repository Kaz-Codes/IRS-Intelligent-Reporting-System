import { keepPreviousData } from '@tanstack/react-query'


export const DASHBOARD_QUERY_OPTIONS = {
  staleTime: 60_000,
  gcTime: 5 * 60_000,
  placeholderData: keepPreviousData,
  retry: false,
} as const
