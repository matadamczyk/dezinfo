import type { AnalysisResponse } from '../types/analysis';

function formatTimestamp(iso?: string): string {
  const date = iso ? new Date(iso) : new Date();
  if (Number.isNaN(date.getTime())) {
    return new Date().toLocaleString('pl-PL');
  }
  return date.toLocaleString('pl-PL', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatFilenameStamp(iso?: string): string {
  const date = iso ? new Date(iso) : new Date();
  const safe = Number.isNaN(date.getTime()) ? new Date() : date;
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${safe.getFullYear()}${pad(safe.getMonth() + 1)}${pad(safe.getDate())}-${pad(safe.getHours())}${pad(safe.getMinutes())}`;
}

function formatSentiment(sentiment: string): string {
  const lower = (sentiment || '').toLowerCase();
  if (lower.includes('neg')) return 'Negatywny';
  if (lower.includes('pos')) return 'Pozytywny';
  return 'Neutralny';
}

function formatSourceType(sourceType: string): string {
  const lower = (sourceType || '').toLowerCase();
  if (lower === 'wikipedia' || lower === 'wiki') return 'Wikipedia';
  if (lower === 'demagog') return 'Demagog';
  return sourceType || 'Źródło';
}

function toBlockquote(text: string): string {
  const cleaned = (text || '').trim();
  if (!cleaned) return '> *(brak treści)*';
  return cleaned
    .split('\n')
    .map((line) => `> ${line}`)
    .join('\n');
}

export function buildMarkdownReport(analysis: AnalysisResponse, fallbackText = ''): string {
  const original = analysis.original_text || fallbackText || '';
  const toxicityPct = `${Math.round(analysis.style.toxicity_score * 100)}%`;
  const toxicityStatus = analysis.style.is_toxic ? 'Toksyczny / mowa nienawiści' : 'Brak toksyczności';
  const generatedAt = formatTimestamp(analysis.created_at);

  const lines: string[] = [
    '# Raport analizy dezinformacji i toksyczności — Dezinfo Guard',
    '',
    `- **Data analizy:** ${generatedAt}`,
    ...(analysis.history_id ? [`- **ID w historii:** #${analysis.history_id}`] : []),
    `- **Werdykt Fact-Checkingu:** **${analysis.fact_check.verdict}**`,
    `- **Ocena toksyczności (HerBERT):** ${toxicityPct} (${toxicityStatus})`,
    `- **Sentyment:** ${formatSentiment(analysis.style.sentiment)}`,
    '',
    '## 1. Oryginalna wypowiedź',
    '',
    toBlockquote(original),
    '',
    '## 2. Werdykt i uzasadnienie merytoryczne',
    '',
    `**Werdykt:** ${analysis.fact_check.verdict}`,
    '',
    analysis.fact_check.explanation || 'Brak dodatkowego uzasadnienia.',
    '',
    '## 3. Źródła referencyjne (Grounding)',
    '',
  ];

  const sources = analysis.fact_check.sources ?? [];
  if (sources.length > 0) {
    sources.forEach((src, idx) => {
      const badge = formatSourceType(src.source_type);
      lines.push(
        `${idx + 1}. **[${src.title}](${src.url})** — *${badge}* (\`dist: ${src.distance.toFixed(2)}\`)`
      );
      if (src.snippet) {
        lines.push(`   ${src.snippet}`);
      }
    });
  } else {
    lines.push('_Brak cytowanych źródeł referencyjnych dla tej analizy._');
  }

  lines.push(
    '',
    '## 4. Moderacja i neutralizacja tekstu',
    '',
    '### Wersja ocenzurowana',
    '',
    toBlockquote(analysis.fact_check.censored_text),
    '',
    '### Neutralna korekta (bez manipulacji i emocjonalnego języka)',
    '',
    toBlockquote(analysis.fact_check.neutralized_text),
    '',
    '## 5. Podgraf wiedzy (Hybrid GraphRAG)',
    ''
  );

  const edges = analysis.fact_check.subgraph_edges ?? [];
  if (edges.length > 0) {
    edges.forEach(([source, relation, target]) => {
      lines.push(`- \`${source}\` —[${relation}]→ \`${target}\``);
    });
  } else {
    lines.push('_Brak wyodrębnionych powiązań w podgrafie wiedzy._');
  }

  lines.push(
    '',
    '---',
    '_Wygenerowano przez Dezinfo Guard (WSEI NLP — Hybrid GraphRAG + HerBERT)_',
    ''
  );

  return lines.join('\n');
}

export function downloadMarkdownReport(analysis: AnalysisResponse, fallbackText = ''): void {
  const markdown = buildMarkdownReport(analysis, fallbackText);
  const blob = new Blob([markdown], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  const idPart = analysis.history_id ? `-${analysis.history_id}` : '';
  link.href = url;
  link.download = `raport-dezinfo-${formatFilenameStamp(analysis.created_at)}${idPart}.md`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function printReport(): void {
  window.print();
}
