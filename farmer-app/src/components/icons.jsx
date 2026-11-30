// Single icon layer for the Farmer App: consistent Lucide line icons, one stroke width.
// The backend sends icon *keys* (e.g. "truck", "crop:soybean"); this file maps them to SVG icons.
import {
  Bean, CalendarDays, CircleAlert, CircleCheck, Clock, Droplets, FileText, FlaskConical, Flower2, Info, Leaf, MapPin,
  Megaphone, MessageSquare, NotebookPen, Nut, Package, Receipt, Shovel, ShoppingCart, SprayCan, Sprout, Stethoscope, Store,
  Tractor, TrendingUp, Truck, Users, Wallet, Wheat,
} from 'lucide-react'

export const STROKE = 1.9

export const CROP_ICONS = { soybean: Bean, wheat: Wheat, chana: Nut, maize: Sprout, mustard: Flower2, onion: Leaf }
export const ACTIVITY_ICONS = {
  sowing: Sprout, irrigation: Droplets, fertilizer: FlaskConical, spraying: SprayCan, weeding: Shovel, harvest: Wheat,
  other: NotebookPen, meeting: Users, collection: Truck,
}
const KEYS = {
  truck: Truck, wallet: Wallet, receipt: Receipt, pin: MapPin, 'trending-up': TrendingUp, store: Store, megaphone: Megaphone,
  stethoscope: Stethoscope, message: MessageSquare, cart: ShoppingCart, tractor: Tractor, spray: SprayCan, package: Package,
  note: NotebookPen, check: CircleCheck, alert: CircleAlert, blocked: CircleAlert, partial: Clock, info: Info, users: Users,
  calendar: CalendarDays, file: FileText,
}

export function resolveIcon(key) {
  if (!key) return Info
  if (key.startsWith('crop:')) return CROP_ICONS[key.slice(5)] || Sprout
  if (key.startsWith('activity:')) return ACTIVITY_ICONS[key.slice(9)] || NotebookPen
  return KEYS[key] || Info
}

const TONES = {
  green: 'bg-leaf-50 text-leaf-700 ring-leaf-100',
  saffron: 'bg-turmeric-100 text-turmeric-600 ring-turmeric-100',
  blue: 'bg-sky-100 text-sky-700 ring-sky-100',
  red: 'bg-clay-100 text-clay-600 ring-clay-100',
  neutral: 'bg-soil-100 text-soil-700 ring-soil-200',
  solid: 'bg-leaf-800 text-white ring-leaf-800',
}
/** Icon inside a square tile; used for list leading icons. */
export function IconTile({ icon: Icon, k, size = 'md', tone = 'green', className = '' }) {
  const I = Icon || resolveIcon(k)
  const s = { sm: ['h-9 w-9', 18], md: ['h-11 w-11', 22], lg: ['h-14 w-14', 28] }[size]
  return (
    <span className={`grid shrink-0 place-items-center rounded-lg ring-1 ring-inset ${TONES[tone]} ${s[0]} ${className}`} aria-hidden>
      <I size={s[1]} strokeWidth={STROKE} />
    </span>
  )
}

export function CropIcon({ code, size = 'md', tone = 'green' }) {
  return <IconTile icon={CROP_ICONS[code] || Sprout} size={size} tone={tone} />
}
