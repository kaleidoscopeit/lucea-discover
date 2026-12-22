<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { ScanInfo } from './models'
defineProps<{ scan: ScanInfo }>()
const { t, locale } = useI18n()
const duration = (value: number | null | undefined) => {
  if (value == null) return ''
  let n = Math.floor(Math.max(0, value))
  if (!n) return t('dynamic.less_than_1_s')
  const days = Math.floor(n / 86400)
  n %= 86400
  const hours = Math.floor(n / 3600)
  n %= 3600
  const minutes = Math.floor(n / 60),
    seconds = n % 60
  return [
    days ? `${days} ${t('ui.day_short')}` : '',
    hours ? `${hours} h` : '',
    minutes ? `${minutes} min` : '',
    `${seconds} s`
  ]
    .filter(Boolean)
    .join(' ')
}
</script>
<template>
  <span>
    {{ $t('ui.duration') }} {{ duration(scan.duration_seconds) || '—' }}
    <template v-if="scan.files_seen !== null">
      · {{ scan.files_seen.toLocaleString(locale) }} {{ $t('ui.files_encountered') }} ·
      {{ (scan.files_processed ?? 0).toLocaleString(locale) }} {{ $t('ui.processed_files') }}
    </template>
  </span>
</template>
