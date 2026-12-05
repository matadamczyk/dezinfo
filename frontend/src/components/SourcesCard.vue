<script setup lang="ts">
import { computed } from 'vue';
import { BookOpen, ExternalLink, FileSearch, ShieldCheck, Globe } from 'lucide-vue-next';
import type { SourceItem, VerdictType } from '../types/analysis';

const props = defineProps<{
  sources: SourceItem[];
  verdict: VerdictType;
}>();

const countLabel = computed(() => {
  const n = props.sources.length;
  if (n === 0) return 'Brak dopasowań';
  if (n === 1) return '1 źródło';
  if (n >= 2 && n <= 4) return `${n} źródła`;
  return `${n} źródeł`;
});

const emptyStateMessage = computed(() => {
  const upper = (props.verdict || '').trim().toUpperCase();
  if (upper === 'MANIPULACJA') {
    return 'Wpis został przechwycony przez regułę bezpieczeństwa (np. wykrycie Prompt Injection) lub nie wymagał cytowania zewnętrznych dokumentów referencyjnych.';
  }
  return 'Brak wystarczająco bliskich dokumentów w indeksie wektorowym ChromaDB (Wikipedia / Demagog), na których można by rzetelnie oprzeć weryfikację tej wypowiedzi.';
});

function sourceBadge(sourceType: string) {
  const normalized = sourceType.toLowerCase();
  if (normalized === 'demagog') {
    return {
      label: 'Demagog',
      classes: 'bg-[#FEF7EC] text-[#B45309] border-[#FDE68A]',
      icon: ShieldCheck,
    };
  }
  if (normalized === 'wikipedia' || normalized === 'wiki') {
    return {
      label: 'Wikipedia',
      classes: 'bg-[#EDF2E7] text-[#3F5E2A] border-[#DCE5D5]',
      icon: Globe,
    };
  }
  return {
    label: sourceType || 'Źródło',
    classes: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
    icon: BookOpen,
  };
}

function formatHostname(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
}
</script>

<template>
  <section class="rounded-2xl border border-[#E6E8E2] bg-white p-5 sm:p-6 shadow-xs space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2.5">
        <div class="p-2 rounded-xl bg-[#EDF2E7] border border-[#DCE5D5] text-[#3F5E2A]">
          <BookOpen class="w-4 h-4" />
        </div>
        <div>
          <h3 class="text-xs uppercase font-mono tracking-wider text-[#646A61] font-semibold">
            Źródła referencyjne (Grounding)
          </h3>
          <p class="text-xs text-[#646A61]">
            Dokumenty z bazy wiedzy ChromaDB użyte do uzasadnienia werdyktu
          </p>
        </div>
      </div>

      <span class="px-2.5 py-1 rounded-full text-xs font-medium bg-[#FAFBF9] border border-[#E6E8E2] text-[#646A61]">
        {{ countLabel }}
      </span>
    </div>

    <div v-if="sources.length > 0" class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <article
        v-for="(source, index) in sources"
        :key="`${source.url}-${index}`"
        class="group rounded-xl border border-[#E6E8E2] bg-[#FAFBF9] hover:bg-white hover:border-[#C8D3BE] transition-all p-4 flex flex-col justify-between gap-3"
      >
        <div class="space-y-2.5">
          <div class="flex items-center justify-between gap-2">
            <span
              :class="[
                'inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border',
                sourceBadge(source.source_type).classes,
              ]"
            >
              <component :is="sourceBadge(source.source_type).icon" class="w-3 h-3 shrink-0" />
              {{ sourceBadge(source.source_type).label }}
            </span>

            <span
              class="text-[11px] font-mono text-[#646A61] bg-white border border-[#E6E8E2] px-2 py-0.5 rounded-md"
              title="Odległość L2 w przestrzeni embeddingów ChromaDB (im niższa, tym bliższe dopasowanie)"
            >
              dist: {{ source.distance.toFixed(2) }}
            </span>
          </div>

          <a
            :href="source.url"
            target="_blank"
            rel="noopener noreferrer"
            class="flex items-start justify-between gap-2 text-sm font-semibold text-[#181A17] group-hover:text-[#3F5E2A] transition-colors leading-snug"
          >
            <span>{{ source.title }}</span>
            <ExternalLink class="w-4 h-4 shrink-0 mt-0.5 text-[#646A61] group-hover:text-[#3F5E2A] transition-colors" />
          </a>

          <p v-if="source.snippet" class="text-xs text-[#4B5149] leading-relaxed">
            {{ source.snippet }}
          </p>
        </div>

        <div class="pt-2 border-t border-[#ECEEE8] flex items-center justify-between gap-2 text-[11px] text-[#646A61]">
          <span class="truncate font-mono">{{ formatHostname(source.url) }}</span>
          <a
            :href="source.url"
            target="_blank"
            rel="noopener noreferrer"
            class="shrink-0 font-medium text-[#3F5E2A] hover:underline"
          >
            Otwórz źródło →
          </a>
        </div>
      </article>
    </div>

    <div
      v-else
      class="rounded-xl border border-dashed border-[#D7DBD2] bg-[#FAFBF9] p-5 flex items-start gap-3 text-sm text-[#646A61]"
    >
      <FileSearch class="w-5 h-5 text-[#646A61] shrink-0 mt-0.5" />
      <div class="space-y-1">
        <p class="font-medium text-[#181A17]">Brak cytowanych źródeł dla tej analizy</p>
        <p class="text-xs leading-relaxed">{{ emptyStateMessage }}</p>
      </div>
    </div>
  </section>
</template>
