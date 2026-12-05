<script setup lang="ts">
import { ref, computed } from 'vue';
import { Network, Table, LayoutGrid, ArrowRight, X, Sparkles } from 'lucide-vue-next';

const props = defineProps<{
  edges: [string, string, string][];
}>();

const activeView = ref<'cards' | 'svg' | 'table'>('cards');
const hoveredNode = ref<string | null>(null);
const selectedNode = ref<string | null>(null);

interface RelationGroup {
  relation: string;
  relationLabel: string;
  targets: string[];
  tone: 'contradiction' | 'confirmation' | 'neutral';
}

interface EntityCardGroup {
  source: string;
  sourceLabel: string;
  totalEdges: number;
  relations: RelationGroup[];
}

interface LayoutNode {
  id: string;
  label: string;
  lines: string[];
  x: number;
  y: number;
  width: number;
  height: number;
  layer: number;
  role: 'root' | 'entity' | 'target';
}

interface LayoutEdge {
  index: number;
  src: string;
  relation: string;
  relationLabel: string;
  tgt: string;
  path: string;
  labelX: number;
  labelY: number;
  isVirtual: boolean;
  tone: 'contradiction' | 'confirmation' | 'neutral';
}

const VIRTUAL_ROOT_ID = '__ANALYZED_INPUT__';
const SVG_WIDTH = 940;

function formatNodeLabel(name: string): string {
  if (name === VIRTUAL_ROOT_ID) return 'Analizowany wpis';
  return name.replace(/_/g, ' ').replace(/\s+/g, ' ').trim();
}

function formatRelationLabel(name: string): string {
  const cleaned = name.replace(/_/g, ' ').replace(/\s+/g, ' ').trim();
  if (!cleaned) return '';
  if (cleaned === cleaned.toUpperCase()) {
    return cleaned.toLowerCase();
  }
  return cleaned;
}

function classifyRelationTone(relation: string): 'contradiction' | 'confirmation' | 'neutral' {
  const rel = relation.toLowerCase();
  if (rel.includes('sprzecz') || rel.includes('błęd') || rel.includes('kłam') || rel.includes('manip') || rel.includes('narusz')) {
    return 'contradiction';
  }
  if (rel.includes('gwarant') || rel.includes('oficjal') || rel.includes('zgodn') || rel.includes('finans') || rel.includes('potwierdz')) {
    return 'confirmation';
  }
  return 'neutral';
}

function isQueryLikeNode(name: string): boolean {
  const lower = name.toLowerCase();
  return (
    lower.includes('wpis') ||
    lower.includes('tweet') ||
    lower.includes('post') ||
    lower.includes('analizowany_tekst') ||
    lower.includes('wprowadzony_tekst')
  );
}

function wrapLabel(text: string, maxCharsPerLine: number): string[] {
  if (text.length <= maxCharsPerLine) return [text];
  const words = text.split(' ');
  const lines: string[] = [];
  let current = '';

  for (let i = 0; i < words.length; i++) {
    const word = words[i];
    const candidate = current ? `${current} ${word}` : word;
    if (candidate.length <= maxCharsPerLine) {
      current = candidate;
    } else {
      if (current) {
        lines.push(current);
      } else {
        lines.push(word.slice(0, maxCharsPerLine - 1) + '…');
      }
      const rest = (current ? words.slice(i) : words.slice(i + 1)).join(' ');
      if (rest) {
        lines.push(rest.length <= maxCharsPerLine ? rest : rest.slice(0, maxCharsPerLine - 1).trimEnd() + '…');
      }
      return lines.slice(0, 2);
    }
  }

  if (current) lines.push(current);
  return lines.slice(0, 2);
}

const uniqueNodes = computed(() => {
  const set = new Set<string>();
  props.edges.forEach(([src, , tgt]) => {
    if (src) set.add(src);
    if (tgt) set.add(tgt);
  });
  return Array.from(set);
});

// View A: Cards grouped by source entity and deduplicated relation
const entityGroups = computed<EntityCardGroup[]>(() => {
  const map = new Map<string, Map<string, { relation: string; targets: string[] }>>();

  for (const [src, rel, tgt] of props.edges) {
    if (!src || !tgt) continue;
    if (!map.has(src)) {
      map.set(src, new Map());
    }
    const relMap = map.get(src)!;
    const relKey = formatRelationLabel(rel);
    if (!relMap.has(relKey)) {
      relMap.set(relKey, { relation: rel, targets: [] });
    }
    const bucket = relMap.get(relKey)!;
    if (!bucket.targets.includes(tgt)) {
      bucket.targets.push(tgt);
    }
  }

  const groups: EntityCardGroup[] = [];
  for (const [src, relMap] of map.entries()) {
    const relations: RelationGroup[] = [];
    let totalEdges = 0;
    for (const [relLabel, data] of relMap.entries()) {
      totalEdges += data.targets.length;
      relations.push({
        relation: data.relation,
        relationLabel: relLabel,
        targets: data.targets,
        tone: classifyRelationTone(data.relation),
      });
    }
    groups.push({
      source: src,
      sourceLabel: formatNodeLabel(src),
      totalEdges,
      relations,
    });
  }

  return groups.sort((a, b) => b.totalEdges - a.totalEdges);
});

const cardsGridClass = computed(() => {
  const n = entityGroups.value.length;
  if (n <= 1) return 'grid-cols-1';
  if (n === 2) return 'grid-cols-1 md:grid-cols-2';
  return 'grid-cols-1 md:grid-cols-2 xl:grid-cols-3';
});

// View B: Unified graph anchored on "Analizowany wpis" root
const graphLayout = computed(() => {
  const nodesList = uniqueNodes.value;
  if (nodesList.length === 0) {
    return {
      nodes: [] as LayoutNode[],
      edges: [] as LayoutEdge[],
      height: 280,
    };
  }

  const outgoing: Record<string, string[]> = {};
  const inDegree: Record<string, number> = {};
  const outDegree: Record<string, number> = {};

  for (const n of nodesList) {
    outgoing[n] = [];
    inDegree[n] = 0;
    outDegree[n] = 0;
  }

  for (const [src, , tgt] of props.edges) {
    if (!src || !tgt) continue;
    outgoing[src].push(tgt);
    outDegree[src] += 1;
    inDegree[tgt] += 1;
  }

  // Find natural roots (nodes with in-degree 0)
  let naturalRoots = nodesList.filter((n) => inDegree[n] === 0);
  if (naturalRoots.length === 0) {
    const best = [...nodesList].sort((a, b) => outDegree[b] - outDegree[a])[0];
    naturalRoots = [best];
  }

  // Determine whether we already have a single query-like root node or should synthesize "Analizowany wpis"
  const existingQueryRoots = naturalRoots.filter(isQueryLikeNode);
  const useVirtualRoot = existingQueryRoots.length !== 1 || naturalRoots.length > 1;
  const rootId = useVirtualRoot ? VIRTUAL_ROOT_ID : existingQueryRoots[0];

  // Build unified working edge list
  const workingEdges: { src: string; rel: string; tgt: string; isVirtual: boolean }[] = [];
  if (useVirtualRoot) {
    const sortedRoots = [...naturalRoots].sort((a, b) => outDegree[b] - outDegree[a]);
    for (const r of sortedRoots) {
      workingEdges.push({ src: rootId, rel: '', tgt: r, isVirtual: true });
    }
  }
  for (const [src, rel, tgt] of props.edges) {
    if (src && tgt) {
      workingEdges.push({ src, rel, tgt, isVirtual: false });
    }
  }

  // Build adjacency on unified graph & assign layers via BFS from rootId
  const allIds = useVirtualRoot ? [rootId, ...nodesList] : [...nodesList];
  const adj: Record<string, string[]> = {};
  for (const id of allIds) adj[id] = [];
  for (const e of workingEdges) {
    adj[e.src]?.push(e.tgt);
  }

  const layerOf: Record<string, number> = { [rootId]: 0 };
  const queue: string[] = [rootId];
  const maxLayerCap = 3;

  while (queue.length > 0) {
    const curr = queue.shift()!;
    const currL = layerOf[curr];
    for (const nxt of adj[curr] || []) {
      if (nxt === curr) continue;
      const nextL = Math.min(currL + 1, maxLayerCap);
      if (layerOf[nxt] === undefined) {
        layerOf[nxt] = nextL;
        queue.push(nxt);
      } else if (nextL > layerOf[nxt] && layerOf[nxt] < maxLayerCap) {
        const isCycle = adj[nxt]?.includes(curr);
        if (!isCycle) {
          layerOf[nxt] = nextL;
          queue.push(nxt);
        }
      }
    }
  }

  for (const id of allIds) {
    if (layerOf[id] === undefined) layerOf[id] = 1;
  }

  const maxLayer = Math.max(...Object.values(layerOf));
  const layers: string[][] = Array.from({ length: maxLayer + 1 }, () => []);
  for (const id of allIds) {
    layers[layerOf[id]].push(id);
  }

  // Order nodes in each layer > 0 by parent order to eliminate edge crossings!
  for (let l = 1; l < layers.length; l++) {
    const prevOrder = new Map(layers[l - 1].map((id, idx) => [id, idx]));
    layers[l].sort((a, b) => {
      const parentsA = workingEdges.filter((e) => e.tgt === a && prevOrder.has(e.src)).map((e) => prevOrder.get(e.src)!);
      const parentsB = workingEdges.filter((e) => e.tgt === b && prevOrder.has(e.src)).map((e) => prevOrder.get(e.src)!);
      const avgA = parentsA.length ? parentsA.reduce((s, v) => s + v, 0) / parentsA.length : 999;
      const avgB = parentsB.length ? parentsB.reduce((s, v) => s + v, 0) / parentsB.length : 999;
      return avgA - avgB;
    });
  }

  const layerCount = layers.length;
  const colWidths = layers.map((_, idx) => {
    if (idx === 0) return 164;
    if (layerCount <= 2) return 230;
    if (layerCount === 3) return idx === 1 ? 190 : 230;
    return 172;
  });

  // Compute X centers with balanced horizontal gaps
  const PAD_X = 28;
  const totalColsW = colWidths.reduce((s, w) => s + w, 0);
  const gapX = layerCount > 1 ? Math.max(70, (SVG_WIDTH - PAD_X * 2 - totalColsW) / (layerCount - 1)) : 0;
  const colXs: number[] = [];
  let cursorX = PAD_X;
  for (let i = 0; i < layerCount; i++) {
    colXs.push(cursorX + colWidths[i] / 2);
    cursorX += colWidths[i] + gapX;
  }

  // Compute wrapped lines & heights
  const nodeMeta: Record<string, { label: string; lines: string[]; width: number; height: number }> = {};
  layers.forEach((col, lIdx) => {
    const w = colWidths[lIdx];
    const maxChars = Math.max(15, Math.floor((w - 38) / 6.7));
    col.forEach((id) => {
      const label = formatNodeLabel(id);
      const lines = wrapLabel(label, maxChars);
      const height = lines.length > 1 ? 48 : 38;
      nodeMeta[id] = { label, lines, width: w, height };
    });
  });

  const ROW_GAP = 16;
  const PAD_TOP = 28;
  const PAD_BOTTOM = 44;

  // Position rightmost leaf layer first, then align parents to the average Y of their children where possible
  const colHeights = layers.map((col) =>
    col.reduce((sum, id, idx) => sum + nodeMeta[id].height + (idx > 0 ? ROW_GAP : 0), 0)
  );
  const contentHeight = Math.max(...colHeights, 160);
  const totalHeight = contentHeight + PAD_TOP + PAD_BOTTOM;

  const nodeMap: Record<string, LayoutNode> = {};
  const layoutNodes: LayoutNode[] = [];

  // Default centered vertical layout per column, then pull single-column parents toward their children's midpoint
  const rawY: Record<string, number> = {};
  layers.forEach((col, lIdx) => {
    let y = PAD_TOP + (contentHeight - colHeights[lIdx]) / 2;
    col.forEach((id) => {
      const h = nodeMeta[id].height;
      rawY[id] = y + h / 2;
      y += h + ROW_GAP;
    });
  });

  // Refine intermediate layers (e.g. layer 1 in a 3-layer tree) to align with their children without overlapping siblings
  for (let l = layers.length - 2; l >= 1; l--) {
    const col = layers[l];
    const desired = col.map((id) => {
      const children = workingEdges
        .filter((e) => e.src === id && layerOf[e.tgt] > l)
        .map((e) => rawY[e.tgt])
        .filter((v) => typeof v === 'number');
      return children.length > 0 ? children.reduce((s, v) => s + v, 0) / children.length : rawY[id];
    });

    // Enforce minimum spacing top-to-bottom
    let minY = PAD_TOP;
    col.forEach((id, idx) => {
      const h = nodeMeta[id].height;
      const top = Math.max(minY, desired[idx] - h / 2);
      rawY[id] = top + h / 2;
      minY = top + h + ROW_GAP;
    });

    // Shift column up if bottom overflowed contentHeight
    const lastId = col[col.length - 1];
    const overflow = rawY[lastId] + nodeMeta[lastId].height / 2 - (PAD_TOP + contentHeight);
    if (overflow > 0) {
      col.forEach((id) => {
        rawY[id] -= overflow;
      });
    }
  }

  // Center root node cleanly on the vertical span of its direct children
  if (layers[0].length === 1 && layers.length > 1) {
    const childrenYs = layers[1].map((id) => rawY[id]);
    if (childrenYs.length > 0) {
      rawY[layers[0][0]] = (Math.min(...childrenYs) + Math.max(...childrenYs)) / 2;
    }
  }

  layers.forEach((col, lIdx) => {
    col.forEach((id) => {
      const meta = nodeMeta[id];
      const role: LayoutNode['role'] = lIdx === 0 ? 'root' : lIdx === 1 && layerCount >= 3 ? 'entity' : 'target';
      const node: LayoutNode = {
        id,
        label: meta.label,
        lines: meta.lines,
        x: colXs[lIdx],
        y: rawY[id],
        width: meta.width,
        height: meta.height,
        layer: lIdx,
        role,
      };
      nodeMap[id] = node;
      layoutNodes.push(node);
    });
  });

  // Build smooth curves
  const srcCounts: Record<string, number> = {};
  const srcTotals: Record<string, number> = {};
  for (const e of workingEdges) {
    srcTotals[e.src] = (srcTotals[e.src] || 0) + 1;
  }

  const layoutEdges: LayoutEdge[] = [];
  workingEdges.forEach((e, index) => {
    const n1 = nodeMap[e.src];
    const n2 = nodeMap[e.tgt];
    if (!n1 || !n2) return;

    const sIdx = srcCounts[e.src] || 0;
    srcCounts[e.src] = sIdx + 1;
    const sTot = srcTotals[e.src] || 1;
    const sOffsetY = sTot > 1 ? ((sIdx / (sTot - 1)) - 0.5) * Math.min(16, n1.height * 0.42) : 0;

    let path = '';
    let labelX = 0;
    let labelY = 0;

    if (n1.layer < n2.layer) {
      const x1 = n1.x + n1.width / 2;
      const y1 = n1.y + sOffsetY;
      const x2 = n2.x - n2.width / 2 - (e.isVirtual ? 2 : 5);
      const y2 = n2.y;
      const dx = Math.max(32, (x2 - x1) * 0.5);
      const cx1 = x1 + dx;
      const cx2 = x2 - dx;

      path = `M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${cx1.toFixed(1)} ${y1.toFixed(1)}, ${cx2.toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`;

      const t = 0.5;
      const mt = 1 - t;
      labelX = mt * mt * mt * x1 + 3 * mt * mt * t * cx1 + 3 * mt * t * t * cx2 + t * t * t * x2;
      labelY = mt * mt * mt * y1 + 3 * mt * mt * t * y1 + 3 * mt * t * t * y2 + t * t * t * y2 - 8;
    } else if (n1.layer > n2.layer) {
      const x1 = n1.x - n1.width / 2;
      const y1 = n1.y - 6;
      const x2 = n2.x + n2.width / 2 + 5;
      const y2 = n2.y - 6;
      const ctrlX = (x1 + x2) / 2;
      const ctrlY = Math.min(y1, y2) - 40;
      path = `M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${ctrlX.toFixed(1)} ${ctrlY.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
      labelX = (x1 + 2 * ctrlX + x2) / 4;
      labelY = (y1 + 2 * ctrlY + y2) / 4 - 6;
    } else {
      const x1 = n1.x + n1.width / 2;
      const y1 = n1.y;
      const x2 = n2.x + n2.width / 2 + 5;
      const y2 = n2.y;
      const bulge = 52;
      path = `M ${x1.toFixed(1)} ${y1.toFixed(1)} C ${(x1 + bulge).toFixed(1)} ${y1.toFixed(1)}, ${(x2 + bulge).toFixed(1)} ${y2.toFixed(1)}, ${x2.toFixed(1)} ${y2.toFixed(1)}`;
      labelX = x1 + bulge * 0.72;
      labelY = (y1 + y2) / 2 - 6;
    }

    layoutEdges.push({
      index,
      src: e.src,
      relation: e.rel,
      relationLabel: formatRelationLabel(e.rel),
      tgt: e.tgt,
      path,
      labelX,
      labelY,
      isVirtual: e.isVirtual,
      tone: classifyRelationTone(e.rel),
    });
  });

  // Gentle vertical de-collision on non-virtual edge labels
  const realEdges = layoutEdges.filter((e) => !e.isVirtual);
  for (let i = 0; i < realEdges.length; i++) {
    for (let j = i + 1; j < realEdges.length; j++) {
      const a = realEdges[i];
      const b = realEdges[j];
      if (Math.abs(a.labelX - b.labelX) < 110 && Math.abs(a.labelY - b.labelY) < 16) {
        if (a.labelY <= b.labelY) {
          a.labelY -= 8;
          b.labelY += 8;
        } else {
          a.labelY += 8;
          b.labelY -= 8;
        }
      }
    }
  }

  return {
    nodes: layoutNodes,
    edges: layoutEdges,
    height: totalHeight,
  };
});

const activeNodeDetails = computed(() => {
  const id = hoveredNode.value || selectedNode.value;
  if (!id || id === VIRTUAL_ROOT_ID) return null;
  const related = props.edges.filter(([s, , t]) => s === id || t === id);
  return {
    id,
    label: formatNodeLabel(id),
    connections: related.length,
  };
});

function getToneClasses(tone: 'contradiction' | 'confirmation' | 'neutral') {
  if (tone === 'contradiction') {
    return {
      pill: 'bg-[#FDF2F2] text-[#B91C1C] border-[#FECACA]',
      targetBox: 'border-[#FECACA]/80 bg-[#FDF2F2]/40',
      stroke: '#B91C1C',
      text: '#B91C1C',
      marker: 'url(#arrow-rose)',
      label: 'Sprzeczność',
    };
  }
  if (tone === 'confirmation') {
    return {
      pill: 'bg-[#ECF5E8] text-[#2D5A27] border-[#C8E0BE]',
      targetBox: 'border-[#C8E0BE]/80 bg-[#ECF5E8]/35',
      stroke: '#3F5E2A',
      text: '#2D5A27',
      marker: 'url(#arrow-forest)',
      label: 'Potwierdzenie',
    };
  }
  return {
    pill: 'bg-[#F6F7F4] text-[#525850] border-[#E2E6DE]',
    targetBox: 'border-[#E6E8E2] bg-[#FAFBF9]',
    stroke: '#94A3B8',
    text: '#646A61',
    marker: 'url(#arrow-neutral)',
    label: 'Semantyka',
  };
}

function isNodeDimmed(nodeId: string): boolean {
  const focus = selectedNode.value;
  if (!focus || focus === nodeId || nodeId === VIRTUAL_ROOT_ID) return false;
  return !graphLayout.value.edges.some(
    (e) => (e.src === focus && e.tgt === nodeId) || (e.tgt === focus && e.src === nodeId)
  );
}

function isEdgeHighlighted(edge: LayoutEdge): boolean {
  const focus = selectedNode.value || hoveredNode.value;
  if (!focus) return false;
  return edge.src === focus || edge.tgt === focus;
}

function isEdgeDimmed(edge: LayoutEdge): boolean {
  const focus = selectedNode.value;
  if (!focus) return false;
  return edge.src !== focus && edge.tgt !== focus;
}

function getNodeVisual(node: LayoutNode) {
  if (node.role === 'root') {
    return {
      fill: '#3F5E2A',
      stroke: '#324B21',
      strokeWidth: 1.5,
      textColor: '#FFFFFF',
      dotColor: '#DCE5D5',
    };
  }

  const isActive = selectedNode.value === node.id || hoveredNode.value === node.id;
  if (isActive) {
    return {
      fill: '#EDF2E7',
      stroke: '#3F5E2A',
      strokeWidth: 2,
      textColor: '#181A17',
      dotColor: '#3F5E2A',
    };
  }

  if (node.role === 'entity') {
    return {
      fill: '#F4F7F0',
      stroke: '#5C7C42',
      strokeWidth: 1.6,
      textColor: '#181A17',
      dotColor: '#3F5E2A',
    };
  }

  return {
    fill: '#FFFFFF',
    stroke: '#D5DBD0',
    strokeWidth: 1.4,
    textColor: '#181A17',
    dotColor: '#8CA872',
  };
}

function handleNodeClick(nodeId: string) {
  if (nodeId === VIRTUAL_ROOT_ID) {
    selectedNode.value = null;
    return;
  }
  selectedNode.value = selectedNode.value === nodeId ? null : nodeId;
}
</script>

<template>
  <section class="rounded-2xl border border-[#E6E8E2] bg-white p-5 sm:p-6 shadow-xs">
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
      <div>
        <h3 class="text-base sm:text-lg font-bold text-[#181A17] flex items-center gap-2">
          <Network class="w-5 h-5 text-[#3F5E2A]" />
          <span>Powiązania w grafie wiedzy</span>
        </h3>
        <p class="text-xs text-[#646A61]">
          Podmioty i relacje z bazy wiedzy wykorzystane podczas weryfikacji wypowiedzi
        </p>
      </div>

      <div class="flex items-center gap-1 p-1 rounded-xl bg-[#F6F7F4] border border-[#E6E8E2] text-xs self-start sm:self-auto no-print">
        <button
          type="button"
          @click="activeView = 'cards'"
          :class="[
            'px-2.5 py-1 font-medium rounded-lg flex items-center gap-1.5 transition-all',
            activeView === 'cards' ? 'bg-[#3F5E2A] text-white shadow-xs' : 'text-[#646A61] hover:text-[#181A17]',
          ]"
        >
          <LayoutGrid class="w-3.5 h-3.5" />
          <span>Powiązania</span>
        </button>

        <button
          type="button"
          @click="activeView = 'svg'"
          :class="[
            'px-2.5 py-1 font-medium rounded-lg flex items-center gap-1.5 transition-all',
            activeView === 'svg' ? 'bg-[#3F5E2A] text-white shadow-xs' : 'text-[#646A61] hover:text-[#181A17]',
          ]"
        >
          <Network class="w-3.5 h-3.5" />
          <span>Graf</span>
        </button>

        <button
          type="button"
          @click="activeView = 'table'"
          :class="[
            'px-2.5 py-1 font-medium rounded-lg flex items-center gap-1.5 transition-all',
            activeView === 'table' ? 'bg-[#3F5E2A] text-white shadow-xs' : 'text-[#646A61] hover:text-[#181A17]',
          ]"
        >
          <Table class="w-3.5 h-3.5" />
          <span>Tabela ({{ edges.length }})</span>
        </button>
      </div>
    </div>

    <div v-if="edges.length === 0" class="py-10 text-center rounded-xl border border-dashed border-[#D7DBD2] bg-[#FAFBF9]">
      <Network class="w-8 h-8 text-[#9CA3AF] mx-auto mb-2" />
      <p class="text-sm text-[#646A61]">Brak powiązanych encji w grafie wiedzy dla tego wpisu.</p>
    </div>

    <!-- VIEW A (DEFAULT): Clean grouped entity cards -->
    <div v-else-if="activeView === 'cards'" class="space-y-4">
      <div :class="['grid gap-4', cardsGridClass]">
        <article
          v-for="group in entityGroups"
          :key="group.source"
          class="rounded-xl border border-[#E6E8E2] bg-[#FAFBF9] p-4 flex flex-col gap-3"
        >
          <div class="flex items-start justify-between gap-2 pb-2.5 border-b border-[#ECEEE8]">
            <div class="flex items-center gap-2 min-w-0">
              <span class="w-2.5 h-2.5 rounded-full bg-[#3F5E2A] shrink-0"></span>
              <h4 class="text-sm font-bold text-[#181A17] leading-snug">
                {{ group.sourceLabel }}
              </h4>
            </div>
            <span class="shrink-0 text-[11px] font-medium text-[#646A61] bg-white border border-[#E6E8E2] px-2 py-0.5 rounded-full">
              {{ group.totalEdges }} {{ group.totalEdges === 1 ? 'powiązanie' : group.totalEdges <= 4 ? 'powiązania' : 'powiązań' }}
            </span>
          </div>

          <div class="space-y-3">
            <div
              v-for="rel in group.relations"
              :key="`${group.source}-${rel.relationLabel}`"
              class="space-y-1.5"
            >
              <span
                :class="[
                  'inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border',
                  getToneClasses(rel.tone).pill,
                ]"
              >
                {{ rel.relationLabel }}
              </span>

              <ul class="space-y-1.5">
                <li
                  v-for="target in rel.targets"
                  :key="target"
                  :class="[
                    'flex items-start gap-2 text-xs text-[#181A17] rounded-lg border px-3 py-2 leading-relaxed',
                    getToneClasses(rel.tone).targetBox,
                  ]"
                >
                  <ArrowRight class="w-3.5 h-3.5 text-[#7A9A58] shrink-0 mt-0.5" />
                  <span>{{ formatNodeLabel(target) }}</span>
                </li>
              </ul>
            </div>
          </div>
        </article>
      </div>

      <div class="flex items-center justify-between text-xs text-[#646A61] px-1">
        <span class="inline-flex items-center gap-1.5">
          <Sparkles class="w-3.5 h-3.5 text-[#3F5E2A]" />
          Pogrupowano według wykrytych podmiotów — pełną sieć zobaczysz w zakładce <strong class="text-[#181A17]">Graf</strong>.
        </span>
        <span class="shrink-0">
          Encji: <strong class="text-[#181A17]">{{ uniqueNodes.length }}</strong>, relacji: <strong class="text-[#181A17]">{{ edges.length }}</strong>
        </span>
      </div>
    </div>

    <!-- VIEW B: Unified SVG graph anchored on "Analizowany wpis" -->
    <div v-else-if="activeView === 'svg'" class="space-y-3">
      <div class="relative w-full overflow-x-auto rounded-xl border border-[#E6E8E2] bg-[#FAFBF9] shadow-xs">
        <svg
          :viewBox="`0 0 ${SVG_WIDTH} ${graphLayout.height}`"
          class="w-full min-w-[700px] h-auto select-none block"
          @click.self="selectedNode = null"
        >
          <defs>
            <pattern id="graph-dot-grid" width="20" height="20" patternUnits="userSpaceOnUse">
              <circle cx="1.5" cy="1.5" r="1" fill="#E3E7DF" />
            </pattern>

            <marker id="arrow-neutral" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#94A3B8" />
            </marker>

            <marker id="arrow-rose" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#B91C1C" />
            </marker>

            <marker id="arrow-forest" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#3F5E2A" />
            </marker>
          </defs>

          <rect
            x="0"
            y="0"
            :width="SVG_WIDTH"
            :height="graphLayout.height"
            fill="url(#graph-dot-grid)"
            @click="selectedNode = null"
          />

          <!-- Edges -->
          <g>
            <g
              v-for="edge in graphLayout.edges"
              :key="`edge-${edge.index}`"
              :opacity="isEdgeDimmed(edge) ? 0.18 : 1"
              class="transition-opacity duration-200"
            >
              <path
                :d="edge.path"
                fill="none"
                :stroke="
                  edge.isVirtual
                    ? (isEdgeHighlighted(edge) ? '#3F5E2A' : '#B5C2A8')
                    : (isEdgeHighlighted(edge) ? '#3F5E2A' : getToneClasses(edge.tone).stroke)
                "
                :stroke-width="isEdgeHighlighted(edge) ? 2.2 : (edge.isVirtual ? 1.5 : 1.6)"
                :stroke-dasharray="edge.isVirtual ? '4 4' : undefined"
                :marker-end="
                  edge.isVirtual
                    ? undefined
                    : (isEdgeHighlighted(edge) ? 'url(#arrow-forest)' : getToneClasses(edge.tone).marker)
                "
                class="transition-all duration-200"
              />

              <text
                v-if="!edge.isVirtual && edge.relationLabel"
                :x="edge.labelX.toFixed(1)"
                :y="edge.labelY.toFixed(1)"
                text-anchor="middle"
                dominant-baseline="central"
                :fill="isEdgeHighlighted(edge) ? '#2D5A27' : getToneClasses(edge.tone).text"
                font-size="9.5"
                :font-weight="isEdgeHighlighted(edge) ? '700' : '500'"
                style="paint-order: stroke; stroke: #FAFBF9; stroke-width: 5px; stroke-linejoin: round;"
              >
                {{ edge.relationLabel }}
              </text>
            </g>
          </g>

          <!-- Nodes -->
          <g>
            <g
              v-for="node in graphLayout.nodes"
              :key="`node-${node.id}`"
              :transform="`translate(${node.x.toFixed(1)}, ${node.y.toFixed(1)})`"
              :opacity="isNodeDimmed(node.id) ? 0.28 : 1"
              class="cursor-pointer transition-opacity duration-200"
              @mouseenter="hoveredNode = node.id"
              @mouseleave="hoveredNode = null"
              @click.stop="handleNodeClick(node.id)"
            >
              <title>{{ node.label }}</title>

              <rect
                :x="(-node.width / 2).toFixed(1)"
                :y="(-node.height / 2).toFixed(1)"
                :width="node.width"
                :height="node.height"
                :rx="node.role === 'root' ? 19 : 11"
                :fill="getNodeVisual(node).fill"
                :stroke="getNodeVisual(node).stroke"
                :stroke-width="getNodeVisual(node).strokeWidth"
              />

              <circle
                :cx="(-node.width / 2 + 15).toFixed(1)"
                cy="0"
                r="4"
                :fill="getNodeVisual(node).dotColor"
              />

              <text
                v-if="node.lines.length === 1"
                :x="(-node.width / 2 + 27).toFixed(1)"
                y="0.5"
                text-anchor="start"
                dominant-baseline="central"
                :fill="getNodeVisual(node).textColor"
                font-size="11.5"
                font-weight="600"
              >
                {{ node.lines[0] }}
              </text>

              <text
                v-else
                :x="(-node.width / 2 + 27).toFixed(1)"
                y="-7.5"
                text-anchor="start"
                dominant-baseline="central"
                :fill="getNodeVisual(node).textColor"
                font-size="11"
                font-weight="600"
              >
                <tspan :x="(-node.width / 2 + 27).toFixed(1)" dy="0">{{ node.lines[0] }}</tspan>
                <tspan :x="(-node.width / 2 + 27).toFixed(1)" dy="15">{{ node.lines[1] }}</tspan>
              </text>
            </g>
          </g>
        </svg>

        <div class="absolute bottom-2.5 right-3 flex items-center gap-3 text-[10px] text-[#646A61] bg-white/95 border border-[#E6E8E2] px-2.5 py-1 rounded-lg shadow-xs backdrop-blur-sm">
          <span class="flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-[#3F5E2A]"></span> Analizowany wpis / podmiot
          </span>
          <span class="flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-[#8CA872]"></span> Powiązany fakt
          </span>
          <span class="flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-[#B91C1C]"></span> Sprzeczność
          </span>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-[#646A61] px-1">
        <div v-if="activeNodeDetails" class="flex items-center gap-2 min-w-0">
          <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#EDF2E7] text-[#3F5E2A] font-semibold">
            {{ activeNodeDetails.label }}
          </span>
          <span>({{ activeNodeDetails.connections }} {{ activeNodeDetails.connections === 1 ? 'relacja' : 'relacje' }})</span>
          <button
            v-if="selectedNode"
            type="button"
            @click="selectedNode = null"
            class="inline-flex items-center gap-0.5 text-[#646A61] hover:text-[#181A17] underline no-print"
          >
            <X class="w-3 h-3" />
            Odznacz
          </button>
        </div>
        <span v-else>Najedź lub kliknij węzeł, aby zobaczyć pełną nazwę i podświetlić jego ścieżkę.</span>

        <span class="shrink-0">
          Encji: <strong class="text-[#181A17]">{{ uniqueNodes.length }}</strong>, relacji: <strong class="text-[#181A17]">{{ edges.length }}</strong>
        </span>
      </div>
    </div>

    <!-- VIEW C: Table -->
    <div v-else class="overflow-x-auto rounded-xl border border-[#E6E8E2] bg-white">
      <table class="w-full text-left text-xs">
        <thead class="bg-[#FAFBF9] text-[#646A61] uppercase tracking-wider font-mono border-b border-[#E6E8E2]">
          <tr>
            <th class="px-4 py-3">Podmiot (Źródło)</th>
            <th class="px-4 py-3">Relacja</th>
            <th class="px-4 py-3">Powiązany fakt / encja</th>
            <th class="px-4 py-3 text-right">Typ</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[#E6E8E2] text-[#181A17]">
          <tr v-for="(edge, idx) in edges" :key="idx" class="hover:bg-[#FAFBF9] transition-colors">
            <td class="px-4 py-3 font-semibold text-[#181A17]">
              {{ formatNodeLabel(edge[0]) }}
            </td>
            <td class="px-4 py-3">
              <span
                :class="[
                  'px-2 py-0.5 rounded-md text-[11px] font-medium border',
                  getToneClasses(classifyRelationTone(edge[1])).pill,
                ]"
              >
                {{ formatRelationLabel(edge[1]) }}
              </span>
            </td>
            <td class="px-4 py-3 text-[#181A17]">
              {{ formatNodeLabel(edge[2]) }}
            </td>
            <td class="px-4 py-3 text-right font-medium" :style="{ color: getToneClasses(classifyRelationTone(edge[1])).text }">
              {{ getToneClasses(classifyRelationTone(edge[1])).label }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
