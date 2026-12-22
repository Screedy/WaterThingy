import { afterEach, expect, test, vi } from 'vitest'
import { today } from '@/lib/format'
import en from '@/i18n/locales/en.json'
import cs from '@/i18n/locales/cs.json'

afterEach(() => vi.useRealTimers())

test('today is the local day, also just after midnight', () => {
  vi.useFakeTimers()
  vi.setSystemTime(new Date('2026-06-30T22:30:00Z')) // 00:30 on 1 July in Prague
  expect(today()).toBe('2026-07-01')
})

test('Czech and English have the same texts', () => {
  const keys = (o, p = '') =>
    Object.entries(o).flatMap(([k, v]) => (typeof v === 'object' ? keys(v, `${p}${k}.`) : [p + k]))
  expect(keys(cs).sort()).toEqual(keys(en).sort())
})
