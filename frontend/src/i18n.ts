import { createI18n } from 'vue-i18n'
import en from './locales/en.json'
import it from './locales/it.json'
import fr from './locales/fr.json'
import de from './locales/de.json'
import es from './locales/es.json'
import type { PdfPolicy } from './models'

export const languages = ['en', 'it', 'fr', 'de', 'es'] as const
export type Language = (typeof languages)[number]
const isLanguage = (value: string | null): value is Language =>
  languages.some((language) => language === value)
let saved: string | null = null
try {
  saved = localStorage.getItem('lucea.language')
} catch {
  /* Storage is optional. */
}
const preferred = isLanguage(saved) ? saved : 'en'
export const i18n = createI18n({
  legacy: false,
  locale: preferred,
  fallbackLocale: 'en',
  messages: { en, it, fr, de, es }
})
export function setLanguage(value: string) {
  if (!isLanguage(value)) return
  i18n.global.locale.value = value
  document.documentElement.lang = value
  try {
    localStorage.setItem('lucea.language', value)
  } catch {
    /* Storage is optional. */
  }
}
document.documentElement.lang = preferred

export type ApiError = { error_code?: string; error_params?: Record<string, unknown> }

const pdfLabels: Record<keyof PdfPolicy, keyof typeof en.policy> = {
  max_file_mb: 'pdfSize',
  timeout_seconds: 'pdfTimeout',
  recycle_mb: 'recycle',
  max_memory_mb: 'memory',
  max_documents: 'maxDocuments'
}

export function apiError({ error_code, error_params = {} }: ApiError) {
  const { t, te } = i18n.global
  const key = `errors.${error_code}`
  if (!error_code || !te(key)) return t('errors.OPERATION_FAILED')
  if (error_code === 'EXTRACTOR_PDF_FIELD_INVALID') {
    const field = error_params.field
    if (typeof field !== 'string' || !Object.hasOwn(pdfLabels, field)) {
      return t('errors.EXTRACTOR_PDF_CONFIG_INVALID')
    }
    return t(key, { field: t(`policy.${pdfLabels[field as keyof PdfPolicy]}`) })
  }
  return t(key, error_params)
}
