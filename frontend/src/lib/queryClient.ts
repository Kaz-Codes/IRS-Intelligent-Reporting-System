import { QueryCache, QueryClient, MutationCache } from '@tanstack/react-query'
import { ApiError } from '@/lib/api/client'
import { forceLogout } from '@/features/auth/forceLogout'


export const queryClient = new QueryClient({
  queryCache: new QueryCache({
    onError: (error) => {
      if (error instanceof ApiError && error.status === 401) forceLogout()
    },
  }),
  mutationCache: new MutationCache({
    onError: (error) => {
      if (error instanceof ApiError && error.status === 401) forceLogout()
    },
  }),
})
