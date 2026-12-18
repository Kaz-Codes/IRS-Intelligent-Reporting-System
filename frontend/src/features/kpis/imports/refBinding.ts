import type { ReferencePager, ReferenceSet } from '@/components/ReferenceList'
import type { ImportsRefKey } from '@/lib/api/kpisImports'


export type RefBinder = (key: ImportsRefKey) => { refs: ReferenceSet; fetchPage: ReferencePager }
