export const STAGE_GROUPS = [
  { key: 'Pre-shipment', statuses: ['Pending to be order', 'TT/LC in Process'] },
  { key: 'Production', statuses: ['Under Production', 'Under Inspection', 'Ready Awaiting Sailing'] },
  { key: 'In transit', statuses: ['In Transit'] },
  { key: 'Clearance', statuses: ['Arrived at Port', 'Under Custom Clearance', 'Under Examination', 'Under Assessment', 'Under De-Stuffing', 'Assigned to Gate Out'] },
  { key: 'Inbound', statuses: ['Arrived at HUB', 'On Road'] },
  { key: 'Closed', statuses: ['Arrived at Works', 'Order Cancelled'] },
] as const

export type StageKey = (typeof STAGE_GROUPS)[number]['key'] | 'all'


export const stageOf = (status: string): StageKey =>
  STAGE_GROUPS.find((g) => (g.statuses as readonly string[]).includes(status))?.key ?? 'Pre-shipment'
