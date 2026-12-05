export type VerdictType = 'Prawda' | 'Fałsz' | 'Manipulacja' | 'Brak danych' | string;

export type SourceType = 'wikipedia' | 'demagog' | string;

export interface SourceItem {
  title: string;
  url: string;
  source_type: SourceType;
  snippet: string;
  distance: number;
}

export interface StyleAnalysis {
  sentiment: string;
  toxicity_score: number;
  is_toxic: boolean;
}

export interface FactCheckAnalysis {
  verdict: VerdictType;
  explanation: string;
  censored_text: string;
  neutralized_text: string;
  subgraph_edges: [string, string, string][];
  sources: SourceItem[];
}

export interface AnalysisResponse {
  style: StyleAnalysis;
  fact_check: FactCheckAnalysis;
  original_text?: string;
}

export interface RawBackendResponse {
  text?: string;
  sentiment?: string;
  toxicity_score?: number;
  is_toxic?: boolean;
  verdict?: string;
  explanation?: string;
  censored_text?: string;
  neutralized_text?: string;
  subgraph_edges?: [string, string, string][];
  sources?: Partial<SourceItem>[];
  style?: StyleAnalysis;
  fact_check?: Omit<FactCheckAnalysis, 'sources'> & { sources?: Partial<SourceItem>[] };
}

export interface UseCase {
  id: string;
  title: string;
  badge: string;
  description: string;
  text: string;
  expectedVerdict: VerdictType;
  mockResponse: AnalysisResponse;
}
