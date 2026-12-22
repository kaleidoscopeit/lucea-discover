<script setup lang="ts">
import type { TextPolicy as Policy } from './models'
const model = defineModel<Policy>({ required: true })
</script>
<template>
  <div class="pdf-policy-fields">
    <label>
      {{ $t('policy.textSize') }}
      <input v-model.number="model.max_file_mb" type="number" min="1" max="128" required />
      <small>{{ $t('policy.textSizeHelp') }}</small>
    </label>
    <label>
      {{ $t('policy.encoding') }}
      <select v-model="model.encoding">
        <option value="utf-8-sig">{{ $t('policy.utf8') }}</option>
        <option value="utf-16">{{ $t('policy.utf16') }}</option>
        <option value="cp1252">Windows-1252</option>
        <option value="iso-8859-1">ISO-8859-1</option>
      </select>
      <small>{{ $t('policy.encodingHelp') }}</small>
    </label>
    <label class="policy-toggle">
      <input type="checkbox" v-model="model.auto_detect" />
      {{ $t('policy.detect') }}
    </label>
    <small>{{ $t('policy.detectHelp') }}</small>
  </div>
</template>
