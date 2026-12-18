export const KPIS_STORES_PAYLOAD_VERSION = 1
export const KPIS_IMPORTS_PAYLOAD_VERSION = 1


export const isVersionMismatch = (expected: number, payload: { payload_version?: unknown } | null | undefined) =>
  !!payload && payload.payload_version !== expected
