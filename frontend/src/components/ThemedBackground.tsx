import {
  Truck, Plane, Warehouse, ShoppingCart, Container, Globe, Route,
  ClipboardList, BarChart3, MessageSquare, Gauge, Users,
  type LucideIcon,
} from 'lucide-react'
import type { PageKey } from '@/theme/tokens'
import { MODULE_ACCENTS, BRAND, VIOLET, GOLD } from '@/theme/tokens'
import { useTheme } from '@/theme/ThemeContext'
import { cn } from '@/lib/utils'
import dashboardLight from '@/assets/landscape-light.svg'
import dashboardDark from '@/assets/landscape-dark.svg'
import logisticsLight from '@/assets/landscape-light.svg'
import logisticsDark from '@/assets/landscape-dark.svg'
import importsLight from '@/assets/landscape-light.svg'
import importsDark from '@/assets/landscape-dark.svg'
import purchasesLight from '@/assets/landscape-light.svg'
import purchasesDark from '@/assets/landscape-dark.svg'
import inventoryLight from '@/assets/landscape-light.svg'
import inventoryDark from '@/assets/landscape-dark.svg'
import loginLight from '@/assets/landscape-light.svg'
import loginDark from '@/assets/landscape-dark.svg'
import assistantLight from '@/assets/landscape-light.svg'
import assistantDark from '@/assets/landscape-dark.svg'

const MODULE_ICON: Partial<Record<PageKey | 'login', LucideIcon>> = {
  dashboard: Gauge,
  purchases: ShoppingCart,
  inventory: Warehouse,
  imports: Plane,
  importsStatus: Container,
  logisticsStatus: Truck,
  truckingStatus: Route,
  dataEntry: ClipboardList,
  logistics: Truck,
  reports: BarChart3,
  assistant: MessageSquare,
  userManagement: Users,
  login: Globe,
}

interface ModulePhotoSet {
  light: string
  dark: string

  scrim?: { light: number; dark: number }

  dull?: boolean
}

const DENSE_SCRIM = { light: 0.80, dark: 0.76 }
const DULL_FILTER = 'saturate(0.65) brightness(0.94) contrast(0.97)'


const MODULE_PHOTOS: Partial<Record<PageKey | 'login', ModulePhotoSet>> = {
  dashboard: { light: dashboardLight, dark: dashboardDark, scrim: { light: 0.58, dark: 0.62 }, dull: true },
  logistics: { light: logisticsLight, dark: logisticsDark, scrim: DENSE_SCRIM, dull: true },
  imports: { light: importsLight, dark: importsDark, scrim: DENSE_SCRIM, dull: true },
  purchases: { light: purchasesLight, dark: purchasesDark, scrim: DENSE_SCRIM, dull: true },
  inventory: { light: inventoryLight, dark: inventoryDark, scrim: DENSE_SCRIM, dull: true },
  login: { light: loginLight, dark: loginDark },
  assistant: { light: assistantLight, dark: assistantDark, scrim: { light: 0.32, dark: 0.76 } },
}

function ModulePhoto({ photo, className }: { photo: ModulePhotoSet; className?: string }) {
  const { dark } = useTheme()
  const scrimOpacity = dark ? (photo.scrim?.dark ?? 0.4) : (photo.scrim?.light ?? 0.3)
  return (
    <div aria-hidden className={cn('pointer-events-none absolute inset-0 z-0 overflow-hidden', className)}>
      <img
        src={dark ? photo.dark : photo.light}
        alt=""
        className="h-full w-full object-cover"
        style={photo.dull ? { filter: DULL_FILTER } : undefined}
      />
      {/* Scrim so cards can go semi-transparent anywhere on the page and
          still keep their text readable over busy parts of the photo. */}
      <div
        className="absolute inset-0"
        style={{ background: dark ? `rgba(11,14,20,${scrimOpacity})` : `rgba(255,255,255,${scrimOpacity})` }}
      />
    </div>
  )
}

interface Props {
  module?: PageKey | 'login'

  variant?: 'ambient' | 'hero' | 'split'
  className?: string
}

export function ThemedBackground({ module = 'dashboard', variant = 'ambient', className }: Props) {
  const photo = MODULE_PHOTOS[module]
  if (photo) return <ModulePhoto photo={photo} className={className} />

  const Icon = MODULE_ICON[module] ?? Globe
  const accent = module === 'login' ? BRAND : MODULE_ACCENTS[module as PageKey] ?? BRAND
  const isHero = variant === 'hero'
  const isSplit = variant === 'split'

  return (
    <div
      aria-hidden
      className={cn('pointer-events-none absolute inset-0 z-0 overflow-hidden', className)}
    >
      {/* Smoky aurora blobs — slow, blurred, accent-tinted depth */}
      <div
        className="animate-aurora absolute rounded-full blur-3xl"
        style={{
          left: '-10%', top: '-15%', width: '55%', height: '55%',
          background: accent, opacity: isHero ? 0.3 : 0.12, ['--aurora-dur' as string]: '30s',
        }}
      />
      <div
        className="animate-aurora absolute rounded-full blur-3xl"
        style={{
          right: '-12%', bottom: '-18%', width: '50%', height: '50%',
          background: VIOLET, opacity: isHero ? 0.24 : isSplit ? 0.08 : 0.1,
          ['--aurora-dur' as string]: '36s', animationDelay: '-10s',
        }}
      />
      {isHero && (
        <div
          className="animate-aurora absolute rounded-full blur-3xl"
          style={{
            left: '35%', top: '45%', width: '40%', height: '40%',
            background: GOLD, opacity: 0.14,
            ['--aurora-dur' as string]: '34s', animationDelay: '-16s',
          }}
        />
      )}

      {/* Single large, static watermark motif — the module's identity,
          anchored top-right so it sits in the open header band every page
          has above its first card row, instead of a bottom corner that a
          dense content grid always ends up covering entirely. */}
      <Icon
        size={isHero ? 460 : isSplit ? 420 : 340}
        strokeWidth={1}
        className="absolute"
        style={{
          right: isSplit ? '-10%' : '-4%',
          top: isHero ? '-12%' : isSplit ? '-8%' : '-10%',
          color: accent,
          opacity: isHero ? 0.22 : isSplit ? 0.12 : 0.16,
          transform: 'rotate(8deg)',
        }}
      />
    </div>
  )
}
