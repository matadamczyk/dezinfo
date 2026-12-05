<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue';
import { X, History, Trash2, RefreshCw, Clock, AlertCircle, Inbox } from 'lucide-vue-next';
import type { HistoryEntry, VerdictType } from '../types/analysis';

const props = defineProps<{
  isOpen: boolean;
  items: HistoryEntry[];
  loading: boolean;
  error: string | null;
  activeId?: number;
  deletingId: number | null;
  backendOnline: boolean | null;
}>();

const emit = defineEmits<{
  (e: 'close'): void;
  (e: 'select', entry: HistoryEntry): void;
  (e: 'delete', id: number): void;
  (e: 'refresh'): void;
}>();

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.isOpen) {
    emit('close');
  }
}

onMounted(() => window.addEventListener('keydown', handleKeydown));
onUnmounted(() => window.removeEventListener('keydown', handleKeydown));

function verdictBadgeClasses(verdict: VerdictType): string {
  const upper = (verdict || '').trim().toUpperCase();
  if (upper === 'PRAWDA') return 'bg-[#ECF5E8] text-[#2D5A27] border-[#C8E0BE]';
  if (upper === 'FAŁSZ' || upper === 'FALSZ') return 'bg-[#FDF2F2] text-[#B91C1C] border-[#FECACA]';
  if (upper === 'MANIPULACJA') return 'bg-[#FEF7EC] text-[#B45309] border-[#FDE68A]';
  return 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]';
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('pl-PL', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}
</script>

<template>
  <Teleport to="body">
    <Transition
      enter-active-class="transition-opacity duration-200 ease-out"
      enter-from-class="opacity-0"
      enter-to-class="opacity-100"
      leave-active-class="transition-opacity duration-150 ease-in"
      leave-from-class="opacity-100"
      leave-to-class="opacity-0"
    >
      <div
        v-if="isOpen"
        class="fixed inset-0 z-50 bg-[#181A17]/30 backdrop-blur-[1px] no-print"
        @click="emit('close')"
      />
    </Transition>

    <Transition
      enter-active-class="transition-transform duration-200 ease-out"
      enter-from-class="translate-x-full"
      enter-to-class="translate-x-0"
      leave-active-class="transition-transform duration-150 ease-in"
      leave-from-class="translate-x-0"
      leave-to-class="translate-x-full"
    >
      <aside
        v-if="isOpen"
        role="dialog"
        aria-modal="true"
        aria-label="Historia analiz"
        class="fixed top-0 right-0 bottom-0 z-50 w-full max-w-md bg-white border-l border-[#E6E8E2] shadow-xl flex flex-col no-print"
      >
        <div class="px-5 py-4 border-b border-[#E6E8E2] flex items-center justify-between gap-3 bg-[#FAFBF9]">
          <div class="flex items-center gap-2.5">
            <div class="h-8 w-8 rounded-xl bg-[#EDF2E7] border border-[#DCE5D5] text-[#3F5E2A] flex items-center justify-center">
              <History class="w-4 h-4" />
            </div>
            <div>
              <h2 class="text-sm font-bold text-[#181A17]">Historia analiz</h2>
              <p class="text-xs text-[#646A61]">Zapisane wyniki z bazy SQLite ({{ items.length }})</p>
            </div>
          </div>

          <div class="flex items-center gap-1.5">
            <button
              type="button"
              @click="emit('refresh')"
              :disabled="loading"
              class="p-2 rounded-lg text-[#646A61] hover:text-[#181A17] hover:bg-[#EDF2E7] transition-colors disabled:opacity-50"
              title="Odśwież historię"
            >
              <RefreshCw class="w-4 h-4" :class="{ 'animate-spin': loading }" />
            </button>
            <button
              type="button"
              @click="emit('close')"
              class="p-2 rounded-lg text-[#646A61] hover:text-[#181A17] hover:bg-[#F3F4F6] transition-colors"
              title="Zamknij panel"
            >
              <X class="w-4 h-4" />
            </button>
          </div>
        </div>

        <div class="flex-1 overflow-y-auto p-4 space-y-3">
          <div
            v-if="backendOnline === false"
            class="rounded-xl border border-[#FDE68A] bg-[#FEF7EC] p-3.5 text-xs text-[#92400E] flex items-start gap-2.5"
          >
            <AlertCircle class="w-4 h-4 shrink-0 mt-0.5" />
            <div>
              <p class="font-semibold">Backend FastAPI jest offline</p>
              <p class="mt-0.5 leading-relaxed">
                Trwała historia w SQLite wymaga uruchomionego backendu. Analizy wykonywane w trybie Mock nie zapisują się w bazie.
              </p>
            </div>
          </div>

          <div
            v-if="error"
            class="rounded-xl border border-[#FECACA] bg-[#FDF2F2] p-3.5 text-xs text-[#B91C1C] flex items-start gap-2.5"
          >
            <AlertCircle class="w-4 h-4 shrink-0 mt-0.5" />
            <span>{{ error }}</span>
          </div>

          <div v-if="loading && items.length === 0" class="py-12 text-center text-xs text-[#646A61]">
            Wczytywanie historii analiz...
          </div>

          <div
            v-else-if="!loading && items.length === 0"
            class="py-12 px-4 text-center space-y-2.5 text-[#646A61]"
          >
            <div class="mx-auto h-11 w-11 rounded-2xl bg-[#F6F7F4] border border-[#E6E8E2] flex items-center justify-center">
              <Inbox class="w-5 h-5 text-[#646A61]" />
            </div>
            <p class="text-sm font-semibold text-[#181A17]">Brak zapisanych analiz</p>
            <p class="text-xs leading-relaxed">
              Każda analiza wykonana przez API FastAPI zostanie automatycznie zapisana w bazie SQLite i pojawi się tutaj.
            </p>
          </div>

          <div v-else class="space-y-2.5">
            <div
              v-for="entry in items"
              :key="entry.id"
              role="button"
              tabindex="0"
              @click="emit('select', entry)"
              @keydown.enter.prevent="emit('select', entry)"
              :class="[
                'group w-full text-left rounded-xl border p-3.5 transition-all cursor-pointer space-y-2',
                activeId === entry.id
                  ? 'border-[#3F5E2A] bg-[#EDF2E7]/60 shadow-xs'
                  : 'border-[#E6E8E2] bg-[#FAFBF9] hover:bg-white hover:border-[#C8D3BE]',
              ]"
            >
              <div class="flex items-center justify-between gap-2">
                <div class="flex items-center gap-2 min-w-0">
                  <span
                    :class="[
                      'px-2 py-0.5 rounded-full text-[11px] font-semibold border shrink-0',
                      verdictBadgeClasses(entry.verdict),
                    ]"
                  >
                    {{ entry.verdict }}
                  </span>
                  <span class="text-[11px] font-mono text-[#646A61] shrink-0">
                    Toks.: {{ Math.round(entry.toxicity_score * 100) }}%
                  </span>
                </div>

                <button
                  type="button"
                  @click.stop="emit('delete', entry.id)"
                  :disabled="deletingId === entry.id"
                  class="p-1.5 rounded-lg text-[#9CA3AF] hover:text-[#B91C1C] hover:bg-[#FDF2F2] transition-colors disabled:opacity-40"
                  title="Usuń z historii"
                >
                  <Trash2 class="w-3.5 h-3.5" />
                </button>
              </div>

              <p class="text-xs text-[#181A17] leading-relaxed line-clamp-2">
                {{ entry.original_text }}
              </p>

              <div class="flex items-center justify-between text-[11px] text-[#646A61] pt-1 border-t border-[#ECEEE8]">
                <span class="inline-flex items-center gap-1">
                  <Clock class="w-3 h-3" />
                  {{ formatDate(entry.created_at) }}
                </span>
                <span class="font-medium text-[#3F5E2A] opacity-80 group-hover:opacity-100">
                  Otwórz wynik →
                </span>
              </div>
            </div>
          </div>
        </div>
      </aside>
    </Transition>
  </Teleport>
</template>
