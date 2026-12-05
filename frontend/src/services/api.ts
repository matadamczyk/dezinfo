import type { AnalysisResponse, HistoryEntry, RawBackendResponse, SourceItem, VerdictType } from '../types/analysis';
import { generateCustomMockResponse } from '../mock/mockData';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '';

function normalizeVerdict(rawVerdict: string | undefined): VerdictType {
  if (!rawVerdict) return 'Brak danych';
  const upper = rawVerdict.trim().toUpperCase();
  if (upper === 'PRAWDA') return 'Prawda';
  if (upper === 'FAŁSZ' || upper === 'FALSZ') return 'Fałsz';
  if (upper === 'MANIPULACJA') return 'Manipulacja';
  if (upper === 'BRAK DANYCH' || upper === 'NIEZWERYFIKOWANE' || upper === 'BRAK_DANYCH') return 'Brak danych';
  return rawVerdict;
}

function normalizeSources(rawSources: Partial<SourceItem>[] | undefined): SourceItem[] {
  if (!Array.isArray(rawSources)) return [];
  return rawSources
    .filter((item): item is Partial<SourceItem> & { url: string } => {
      const url = typeof item?.url === 'string' ? item.url.trim() : '';
      return url.startsWith('http://') || url.startsWith('https://');
    })
    .map((item) => {
      const rawType = (item.source_type || 'unknown').toLowerCase();
      const sourceType = rawType === 'wiki' ? 'wikipedia' : rawType;
      return {
        title: (item.title || 'Źródło referencyjne').trim(),
        url: item.url.trim(),
        source_type: sourceType,
        snippet: (item.snippet || '').trim(),
        distance: typeof item.distance === 'number' && Number.isFinite(item.distance) ? item.distance : 0,
      };
    });
}

export function normalizeAnalysisResponse(raw: RawBackendResponse, originalText?: string): AnalysisResponse {
  if (raw.style && raw.fact_check) {
    return {
      style: {
        sentiment: raw.style.sentiment || 'neutral',
        toxicity_score: typeof raw.style.toxicity_score === 'number' ? raw.style.toxicity_score : 0,
        is_toxic: Boolean(raw.style.is_toxic),
      },
      fact_check: {
        verdict: normalizeVerdict(raw.fact_check.verdict),
        explanation: raw.fact_check.explanation || '',
        censored_text: raw.fact_check.censored_text || originalText || '',
        neutralized_text: raw.fact_check.neutralized_text || originalText || '',
        subgraph_edges: Array.isArray(raw.fact_check.subgraph_edges) ? raw.fact_check.subgraph_edges : [],
        sources: normalizeSources(raw.fact_check.sources ?? raw.sources),
      },
      original_text: originalText || raw.original_text || raw.text || '',
      history_id: raw.history_id,
      created_at: raw.created_at,
    };
  }

  return {
    style: {
      sentiment: raw.sentiment || 'neutral',
      toxicity_score: typeof raw.toxicity_score === 'number' ? raw.toxicity_score : 0,
      is_toxic: Boolean(raw.is_toxic),
    },
    fact_check: {
      verdict: normalizeVerdict(raw.verdict),
      explanation: raw.explanation || '',
      censored_text: raw.censored_text || originalText || raw.text || '',
      neutralized_text: raw.neutralized_text || originalText || raw.text || '',
      subgraph_edges: Array.isArray(raw.subgraph_edges) ? raw.subgraph_edges : [],
      sources: normalizeSources(raw.sources),
    },
    original_text: originalText || raw.original_text || raw.text || '',
    history_id: raw.history_id,
    created_at: raw.created_at,
  };
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 2000);
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: 'GET',
      signal: controller.signal,
    });
    clearTimeout(timeoutId);
    return response.ok;
  } catch {
    return false;
  }
}

export async function analyzeText(text: string, useMock: boolean): Promise<AnalysisResponse> {
  const trimmed = text.trim();
  if (!trimmed) {
    throw new Error('Treść tekstu do analizy nie może być pusta.');
  }

  if (useMock) {
    await new Promise((resolve) => setTimeout(resolve, 450));
    const mock = generateCustomMockResponse(trimmed);
    mock.original_text = trimmed;
    return mock;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/api/analyze`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ text: trimmed }),
    });

    if (!response.ok) {
      const errorText = await response.text().catch(() => '');
      throw new Error(`Serwer zwrócił błąd HTTP ${response.status}: ${errorText || response.statusText}`);
    }

    const data: RawBackendResponse = await response.json();
    return normalizeAnalysisResponse(data, trimmed);
  } catch (error: unknown) {
    if (error instanceof Error && error.message.includes('HTTP')) {
      throw error;
    }
    throw new Error('Nie można połączyć się z backendem FastAPI. Uruchom backend lub przełącz aplikację w tryb Mock (offline).');
  }
}

interface RawHistoryEntry {
  id: number;
  created_at: string;
  original_text: string;
  verdict: string;
  toxicity_score: number;
  is_toxic: boolean;
  response: RawBackendResponse;
}

export async function fetchHistory(limit = 30): Promise<HistoryEntry[]> {
  const response = await fetch(`${API_BASE_URL}/api/history?limit=${encodeURIComponent(limit)}`, {
    method: 'GET',
  });
  if (!response.ok) {
    const errorText = await response.text().catch(() => '');
    throw new Error(`Nie udało się pobrać historii analiz (HTTP ${response.status}): ${errorText || response.statusText}`);
  }
  const rows: RawHistoryEntry[] = await response.json();
  return rows.map((row) => ({
    id: row.id,
    created_at: row.created_at,
    original_text: row.original_text,
    verdict: normalizeVerdict(row.verdict),
    toxicity_score: typeof row.toxicity_score === 'number' ? row.toxicity_score : 0,
    is_toxic: Boolean(row.is_toxic),
    response: {
      ...normalizeAnalysisResponse(row.response, row.original_text),
      history_id: row.id,
      created_at: row.created_at,
    },
  }));
}

export async function deleteHistoryItem(id: number): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/history/${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    const errorText = await response.text().catch(() => '');
    throw new Error(`Nie udało się usunąć wpisu historii (HTTP ${response.status}): ${errorText || response.statusText}`);
  }
}
