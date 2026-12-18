import { useEffect, useRef, useState } from 'react'
import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  NOTIFICATION_PAGE_SIZE,
  fetchUnreadCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  subscribeToNotifications,
} from './notifications'

export const NOTIFICATION_KEYS = {
  unread: ['notifications', 'unread-count'] as const,
  list: ['notifications', 'list'] as const,
}


export function useUnreadCount() {
  const query = useQuery({
    queryKey: NOTIFICATION_KEYS.unread,
    queryFn: fetchUnreadCount,
    refetchOnWindowFocus: true,
    staleTime: 30_000,
    retry: false,
    throwOnError: false,
  })

  return {
    count: query.isError ? 0 : (query.data ?? 0),
    isLoading: query.isLoading,
  }
}


export function useNotificationList(enabled: boolean) {
  const query = useInfiniteQuery({
    queryKey: NOTIFICATION_KEYS.list,
    queryFn: ({ pageParam }) =>
      listNotifications({ page: pageParam, pageSize: NOTIFICATION_PAGE_SIZE }),
    initialPageParam: 1,
    getNextPageParam: (last) => {
      const { page, total_pages } = last.pagination
      return page < total_pages ? page + 1 : undefined
    },
    enabled,
    staleTime: 30_000,
    retry: false,
    throwOnError: false,
  })

  return {
    ...query,
    rows: query.data?.pages.flatMap((p) => p.rows) ?? [],
    total: query.data?.pages[0]?.pagination.total ?? 0,
  }
}


export function useMarkRead() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: markNotificationRead,
    onMutate: async () => {
      await queryClient.cancelQueries({ queryKey: NOTIFICATION_KEYS.unread })
      const previous = queryClient.getQueryData<number>(NOTIFICATION_KEYS.unread)
      queryClient.setQueryData<number>(NOTIFICATION_KEYS.unread, (n) =>
        Math.max(0, (n ?? 0) - 1),
      )
      return { previous }
    },
    onError: (_error, _id, context) => {
      if (context?.previous !== undefined) {
        queryClient.setQueryData(NOTIFICATION_KEYS.unread, context.previous)
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: NOTIFICATION_KEYS.unread })
      queryClient.invalidateQueries({ queryKey: NOTIFICATION_KEYS.list })
    },
  })
}

export function useMarkAllRead() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: () => {
      queryClient.setQueryData(NOTIFICATION_KEYS.unread, 0)
      queryClient.invalidateQueries({ queryKey: NOTIFICATION_KEYS.list })
    },
  })
}


export function useNotificationSocket() {
  const queryClient = useQueryClient()
  const [connected, setConnected] = useState(false)

  const clientRef = useRef(queryClient)
  clientRef.current = queryClient

  useEffect(() => {
    const unsubscribe = subscribeToNotifications(
      () => {
        const client = clientRef.current
        client.setQueryData<number>(NOTIFICATION_KEYS.unread, (n) => (n ?? 0) + 1)
        client.invalidateQueries({ queryKey: NOTIFICATION_KEYS.list })
      },
      { onStatus: setConnected },
    )

    return unsubscribe
  }, [])

  return { connected }
}
