import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { PageKey } from '@/theme/tokens'

interface Ctx {
  override: PageKey | null
  setOverride: (module: PageKey | null) => void
}

const ActiveModuleContext = createContext<Ctx | null>(null)

export function ActiveModuleProvider({ children }: { children: ReactNode }) {
  const [override, setOverride] = useState<PageKey | null>(null)
  return <ActiveModuleContext.Provider value={{ override, setOverride }}>{children}</ActiveModuleContext.Provider>
}

function useActiveModuleContext() {
  const ctx = useContext(ActiveModuleContext)
  if (!ctx) throw new Error('useActiveModuleContext must be used within an ActiveModuleProvider')
  return ctx
}

export function useActiveModuleOverride() {
  return useActiveModuleContext().override
}


export function useSetPageModule(module: PageKey | null) {
  const { setOverride } = useActiveModuleContext()
  useEffect(() => {
    setOverride(module)
    return () => setOverride(null)
  }, [module, setOverride])
}
