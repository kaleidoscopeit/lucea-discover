<script setup lang="ts">
import { emptyFilters, extensions, toggleExtension } from './filters'
import type { Source } from './models'
const filters = defineModel<ReturnType<typeof emptyFilters>>({ required: true })
defineProps<{ sources: Source[] }>()
</script>
<template>
  <div class="search-controls">
    <div class="search-mode" role="group" :aria-label="$t('ui.search_mode')">
      <span class="mode-current">{{ $t('ui.text_search_3') }}</span>
      <span class="mode-unavailable">
        {{ $t('ui.semantic') }}
        <small>{{ $t('ui.in_development') }}</small>
      </span>
      <span class="mode-unavailable">
        {{ $t('ui.hybrid') }}
        <small>{{ $t('ui.in_development') }}</small>
      </span>
    </div>
    <div class="search-tools">
      <details class="search-disclosure">
        <summary>
          {{ $t('ui.filters') }}
          <span
            v-if="
              filters.source || filters.folder || filters.extensions || filters.date_from || filters.date_to
            "
            class="filter-dot"
            :aria-label="$t('ui.filters_set')"
          >
            ●
          </span>
        </summary>
        <div class="search-filter-fields">
          <label>
            {{ $t('ui.source_2') }}
            <select v-model="filters.source">
              <option value="">{{ $t('ui.all_sources') }}</option>
              <option v-for="s in sources" :key="s.id" :value="String(s.id)">{{ s.name }}</option>
            </select>
          </label>
          <label>
            {{ $t('ui.folder') }}
            <input
              v-model="filters.folder"
              maxlength="1024"
              :placeholder="$t('ui.e_g_manuals_installations')"
            />
            <small>{{ $t('ui.relative_path_to_the_source_including_subfolders') }}</small>
          </label>
          <div>
            <label>
              {{ $t('ui.extensions') }}
              <input v-model="filters.extensions" maxlength="400" placeholder="pdf, txt, md" />
              <small>{{ $t('ui.comma_separated_leave_blank_to_include_all') }}</small>
            </label>
            <div class="extension-presets">
              <button
                v-for="ext in ['pdf', 'txt', 'md', 'csv', 'html']"
                :key="ext"
                type="button"
                :aria-pressed="extensions(filters.extensions).includes(ext)"
                :class="{ selected: extensions(filters.extensions).includes(ext) }"
                @click="filters.extensions = toggleExtension(filters.extensions, ext)"
              >
                .{{ ext }}
              </button>
            </div>
          </div>
          <label>
            {{ $t('ui.modified_from') }}
            <input v-model="filters.date_from" type="date" min="1970-01-01" max="2262-04-10" />
          </label>
          <label>
            {{ $t('ui.modified_to') }}
            <input v-model="filters.date_to" type="date" min="1970-01-01" max="2262-04-10" />
          </label>
          <p>{{ $t('ui.dates_refer_to_the_file_modification_time_recorded_in_t') }}</p>
          <button type="button" class="text-button" @click="filters = emptyFilters()">
            {{ $t('ui.clear_filters') }}
          </button>
        </div>
      </details>
      <details class="search-disclosure search-guide">
        <summary>{{ $t('ui.how_to_search') }}</summary>
        <div class="search-guide-body">
          <p>{{ $t('ui.text_mode_searches_in_name_and_indexed_text_multiple_wo') }}</p>
          <ul>
            <li>
              <code>{{ $t('examples.phrase') }}</code>
              {{ $t('ui.search_for_a_phrase_in_the_order_indicated') }}
            </li>
            <li>
              <code>{{ $t('examples.exclude') }}</code>
              {{ $t('ui.excludes_documents_containing') }}
              <i>{{ $t('examples.excludedWord') }}</i>
              .
            </li>
            <li>
              <code>{{ $t('examples.alternative') }}</code>
              {{ $t('ui.matches_at_least_one_alternative') }}
            </li>
            <li>
              <code>{{ $t('examples.prefix') }}</code>
              {{ $t('ui.search_for_words_that_begin_with') }}
              <i>{{ $t('examples.prefixWord') }}</i>
              .
            </li>
          </ul>
          <p>{{ $t('ui.exclusions_apply_to_the_entire_search_phrases_follow_th') }}</p>
        </div>
      </details>
    </div>
  </div>
</template>
