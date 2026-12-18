import { ORDER_TYPES, DEPARTMENTS, SHIPMENT_MODES, INCOTERMS } from '../schema'
import { COUNTRIES } from '@/lib/countries'

const COLUMNS = {
  mo: 'MO',
  orderType: 'Order type',
  department: 'Department',
  shipmentMode: 'Shipment mode',
  origin: 'Origin',
  customer: 'Customer',
  incoterm: 'Incoterm',
  jobNo: 'Job number',
  componentDetail: 'Component detail',
  itemName: 'Item name',
  quantity: 'Quantity',
} as const
type ColumnKey = keyof typeof COLUMNS

export interface ParsedImportItem {
  itemName: string | null
  quantity: number | null
}

export interface ParsedImportJob {
  jobNo: string | null
  componentDetail: string | null
  items: ParsedImportItem[]
}

export interface ParsedLogisticsImport {
  moNo: string
  orderType: string | null      // null = blank, or not a known value (warned)
  department: string | null
  shipmentMode: string | null
  incoterm: string | null
  customerName: string | null

  originCountry: string | null

  originCity: string | null
  jobs: ParsedImportJob[]
  warnings: string[]
}

export class ExcelImportError extends Error {}

const normalizeHeader = (raw: unknown) => String(raw ?? '').replace(/\s+/g, ' ').trim().toLowerCase()

function cellText(value: unknown): string | null {
  if (value == null) return null
  const s = String(value).replace(/\s+/g, ' ').trim()
  return s && s !== '-' ? s : null
}

function matchEnum(raw: string | null, options: readonly string[]): string | null {
  if (!raw) return null
  return options.find((o) => o.toLowerCase() === raw.toLowerCase()) ?? null
}


const SHIPMENT_MODE_ALIASES: Record<string, (typeof SHIPMENT_MODES)[number]> = {
  efs: 'EFS',
  nonefs: 'Regular',
  regular: 'Regular',
  pending: 'Pending',
}

function matchShipmentMode(raw: string | null): string | null {
  if (!raw) return null
  return SHIPMENT_MODE_ALIASES[raw.toLowerCase().replace(/[^a-z]/g, '')] ?? null
}


function matchCountry(raw: string | null): string | null {
  if (!raw) return null
  const needle = raw.toLowerCase()
  for (const c of COUNTRIES) {
    if (c.name.toLowerCase() === needle || c.code.toLowerCase() === needle) return c.name
    if (c.also && c.also.toLowerCase().split(/\s+/).includes(needle)) return c.name
  }
  return null
}


function parseNumericCell(value: unknown): number | null {
  if (value == null || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}

export async function parseLogisticsImportFile(file: File): Promise<ParsedLogisticsImport> {
  const XLSX = await import('xlsx')
  const buffer = await file.arrayBuffer()
  const workbook = XLSX.read(buffer, { type: 'array' })
  const sheet = workbook.Sheets[workbook.SheetNames[0]]
  if (!sheet) throw new ExcelImportError('The file has no readable sheet.')

  const rows = XLSX.utils.sheet_to_json<unknown[]>(sheet, { header: 1, raw: true, defval: null })
  if (rows.length < 2) throw new ExcelImportError('The file has no data rows.')

  const header = (rows[0] as unknown[]).map(normalizeHeader)
  const index = {} as Record<ColumnKey, number>
  for (const [key, label] of Object.entries(COLUMNS) as [ColumnKey, string][]) {
    const i = header.indexOf(label.toLowerCase())
    if (i === -1) {
      throw new ExcelImportError(
        `Expected column "${label}" was not found. The file must have these columns: ` +
        `${Object.values(COLUMNS).join(', ')}.`,
      )
    }
    index[key] = i
  }

  const dataRows = rows
    .map((r, i) => ({ cells: r as unknown[], rowNo: i + 1 }))
    .slice(1)
    .filter(({ cells }) => cells.some((c) => cellText(c) !== null))
  if (dataRows.length === 0) throw new ExcelImportError('The file has a header but no data rows.')

  const get = (cells: unknown[], key: ColumnKey) => cells[index[key]]
  const warnings: string[] = []

  const first = dataRows[0].cells
  const moNo = cellText(get(first, 'mo'))
  if (!moNo) throw new ExcelImportError('MO is blank on the first row — MO is required to import a file.')

  const ORDER_KEYS: ColumnKey[] = ['mo', 'orderType', 'department', 'shipmentMode', 'origin', 'customer', 'incoterm']
  for (const { cells, rowNo } of dataRows.slice(1)) {
    const laterMo = cellText(get(cells, 'mo'))
    if (laterMo && laterMo.toLowerCase() !== moNo.toLowerCase()) {
      throw new ExcelImportError(
        `Row ${rowNo} has a different MO ("${laterMo}") than the first row ("${moNo}"). ` +
        `One file must hold one MO.`,
      )
    }
    for (const key of ORDER_KEYS.slice(1)) {
      const later = cellText(get(cells, key))
      const firstValue = cellText(get(first, key))
      if (later && later.toLowerCase() !== (firstValue ?? '').toLowerCase()) {
        warnings.push(`Row ${rowNo}: ${COLUMNS[key]} "${later}" differs from the first row — the first row's value was used.`)
      }
    }
  }

  const unmatched = (label: string, raw: string | null, matched: string | null, what: string) => {
    if (raw && !matched) warnings.push(`${label} "${raw}" isn't a known ${what} — left blank.`)
  }
  const orderTypeRaw = cellText(get(first, 'orderType'))
  const departmentRaw = cellText(get(first, 'department'))
  const shipmentModeRaw = cellText(get(first, 'shipmentMode'))
  const incotermRaw = cellText(get(first, 'incoterm'))
  const originRaw = cellText(get(first, 'origin'))

  const orderType = matchEnum(orderTypeRaw, ORDER_TYPES)
  const department = matchEnum(departmentRaw, DEPARTMENTS)
  const shipmentMode = matchShipmentMode(shipmentModeRaw)
  const incoterm = matchEnum(incotermRaw, INCOTERMS)
  unmatched('Order type', orderTypeRaw, orderType, 'order type')
  unmatched('Department', departmentRaw, department, 'department')
  unmatched('Shipment mode', shipmentModeRaw, shipmentMode, 'shipment mode')
  unmatched('Incoterm', incotermRaw, incoterm, 'incoterm')

  let originCountry: string | null = null
  let originCity: string | null = null
  if (originRaw && orderType === 'Local') {
    originCity = originRaw
    warnings.push(`Origin "${originRaw}" was used as the city — enter the province by hand.`)
  } else if (originRaw) {
    originCountry = matchCountry(originRaw)
    if (!originCountry) {
      originCountry = originRaw
      warnings.push(`Origin "${originRaw}" isn't a known country name — kept as typed; check the spelling.`)
    }
  }

  const jobs: ParsedImportJob[] = []
  for (const { cells, rowNo } of dataRows) {
    const jobNo = cellText(get(cells, 'jobNo'))
    const componentDetail = cellText(get(cells, 'componentDetail'))
    const itemName = cellText(get(cells, 'itemName'))
    const quantityRaw = get(cells, 'quantity')
    const quantity = parseNumericCell(quantityRaw)
    if (cellText(quantityRaw) !== null && quantity === null) {
      warnings.push(`Row ${rowNo}: Quantity "${String(quantityRaw)}" isn't a number — left blank.`)
    }

    let job = jobs[jobs.length - 1]
    if (jobNo || !job) {
      if (!jobNo && (itemName || componentDetail)) {
        warnings.push(`Row ${rowNo}: an item comes before any Job number — it was put under a job with no number.`)
      }
      job = { jobNo, componentDetail, items: [] }
      jobs.push(job)
    } else if (componentDetail) {
      if (!job.componentDetail) job.componentDetail = componentDetail
      else if (componentDetail.toLowerCase() !== job.componentDetail.toLowerCase()) {
        warnings.push(
          `Row ${rowNo}: Component detail "${componentDetail}" has no Job number of its own — ` +
          `kept under job ${job.jobNo ?? '(no number)'} as "${job.componentDetail}".`,
        )
      }
    }

    if (itemName || quantity !== null) job.items.push({ itemName, quantity })
  }

  for (const job of jobs) {
    if (job.items.length === 0) warnings.push(`Job ${job.jobNo ?? '(no number)'} has no items.`)
  }

  return {
    moNo,
    orderType,
    department,
    shipmentMode,
    incoterm,
    customerName: cellText(get(first, 'customer')),
    originCountry,
    originCity,
    jobs,
    warnings,
  }
}
