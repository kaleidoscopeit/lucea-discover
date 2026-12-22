<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { setLanguage } from './i18n'
const { locale, t } = useI18n()
function change(event: Event) {
  setLanguage((event.target as HTMLSelectElement).value)
}
</script>
<template>
  <label class="language-selector">
    {{ t('language') }}
    <select :value="locale" @change="change">
      <option value="en">English</option>
      <option value="it">Italiano</option>
      <option value="fr">Français</option>
      <option value="de">Deutsch</option>
      <option value="es">Español</option>
    </select>
  </label>
</template>
