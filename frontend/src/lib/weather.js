// Open-Meteo weather — keyless + CORS-enabled, so we fetch straight from the browser.
// Location is derived from the garden timezone (Europe/Berlin -> "Berlin") via Open-Meteo geocoding.
// ponytail: no lat/lon stored — add a garden coordinate setting if the timezone city is ever too coarse.

// WMO weather code -> [iconKey, labelKey]. Unlisted codes fall back to overcast.
const WMO = {
  0: ['clear', 'clear'], 1: ['clear', 'mainlyClear'], 2: ['partly', 'partly'], 3: ['cloud', 'overcast'],
  45: ['fog', 'fog'], 48: ['fog', 'fog'],
  51: ['rain', 'drizzle'], 53: ['rain', 'drizzle'], 55: ['rain', 'drizzle'], 56: ['rain', 'drizzle'], 57: ['rain', 'drizzle'],
  61: ['rain', 'rain'], 63: ['rain', 'rain'], 65: ['rain', 'rain'], 66: ['rain', 'rain'], 67: ['rain', 'rain'],
  71: ['snow', 'snow'], 73: ['snow', 'snow'], 75: ['snow', 'snow'], 77: ['snow', 'snow'],
  80: ['rain', 'showers'], 81: ['rain', 'showers'], 82: ['rain', 'showers'],
  85: ['snow', 'snow'], 86: ['snow', 'snow'],
  95: ['thunder', 'thunder'], 96: ['thunder', 'thunder'], 99: ['thunder', 'thunder'],
}
export const wmo = (code) => WMO[code] || ['cloud', 'overcast']

// Icon path sets (multi-path). Night clear -> moon.
const CLOUD = 'M7 18h11a3.5 3.5 0 0 0 0-7 5 5 0 0 0-9.7-1.3A4 4 0 0 0 7 18z'
const ICONS = {
  clear: ['M12 3v2M12 19v2M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M3 12h2M19 12h2M5.2 18.8l1.4-1.4M17.4 6.6l1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z'],
  moon: ['M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z'],
  partly: ['M8 5.5V7M4.6 7.1l1 1M11.4 7.1l-1 1M3.5 11h1.5M7.4 9.3a3 3 0 0 1 4.6 1.2', CLOUD],
  cloud: [CLOUD],
  fog: [CLOUD, 'M5 21h10M8 18h11'],
  rain: [CLOUD, 'M9 20l-1 2.5M13 20l-1 2.5M17 20l-1 2.5'],
  snow: [CLOUD, 'M9 21h.01M13 21h.01M11 22.5h.01M15 22.5h.01'],
  thunder: [CLOUD, 'M12 13l-2.5 4.5H13l-2.5 4.5'],
}
export function iconPaths(iconKey, isDay = true) {
  if (iconKey === 'clear' && !isDay) return ICONS.moon
  return ICONS[iconKey] || ICONS.cloud
}

// Simple watering advisory from current conditions. Returns { key, tone } or null.
// ponytail: heuristic only — the real watering decision belongs in the (not-yet-built) automation engine.
export function advisory(c) {
  if (!c) return null
  if ((c.precipitation ?? 0) >= 0.5) return { key: 'rain', tone: 'info' }
  if (c.temperature_2m >= 27 && c.relative_humidity_2m <= 45) return { key: 'hotDry', tone: 'warn' }
  if (c.temperature_2m <= 2) return { key: 'cold', tone: 'info' }
  return null
}

async function json(url) {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`weather ${r.status}`)
  return r.json()
}

export async function fetchWeather(timezone) {
  const city = (timezone || '').split('/').pop().replace(/_/g, ' ') || 'Berlin'
  const geo = await json(`https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(city)}&count=1`)
  const place = geo.results && geo.results[0]
  if (!place) throw new Error('no geocode')
  const p = new URLSearchParams({
    latitude: place.latitude,
    longitude: place.longitude,
    current: 'temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m',
    hourly: 'temperature_2m,weather_code',
    daily: 'weather_code,temperature_2m_max,temperature_2m_min,sunset',
    timezone: 'auto',
    forecast_days: '4',
  })
  const w = await json(`https://api.open-meteo.com/v1/forecast?${p}`)
  return { city: place.name, ...w }
}
