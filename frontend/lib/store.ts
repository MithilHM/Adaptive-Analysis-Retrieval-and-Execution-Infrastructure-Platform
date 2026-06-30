import { create } from 'zustand';

export interface QueryHistoryItem {
  id: string;
  query_text: string;
  query_type: string;
  semantic_complexity: number;
  retrieval_cost: string;
  reasoning_depth: number;
  entities: string[];
  domains: string[];
  token_budget: number;
  latency_budget_ms: number;
  created_at: string;
  latency_ms?: number;
  cache_hit?: boolean;
  tokensSaved?: number;
  costSaved?: number;
}

export interface DAGNodeStatus {
  node_id: string;
  node_type: string;
  status: 'pending' | 'running' | 'success' | 'failed' | 'retrying';
  latency_ms?: number;
  error_msg?: string;
  result_summary?: any;
}

export interface ExecutionState {
  dag_id: string | null;
  query_id: string | null;
  planner_strategy: string | null;
  status: string;
  total_nodes: number;
  nodes: Record<string, DAGNodeStatus>;
  response: string | null;
  cost_estimate?: number;
  token_usage?: {
    input: number;
    output: number;
    total: number;
  };
  classification?: {
    type: string;
    complexity: number;
    depth: number;
    entities: string[];
  };
  strategy?: {
    name: string;
    estimatedLatency: number;
    nodeCount: number;
  };
  savings?: {
    efficiencyGain: number;
    tokensSaved: number;
    costSaved: number;
  };
}

interface AppState {
  // System stats & health
  systemStatus: 'healthy' | 'degraded';
  kafkaLag: number;
  activeWorkers: number;
  queueDepth: number;
  queriesToday: number;
  avgLatency: number;
  cacheHitPercentage: number;
  
  // Cumulative Savings (Session Stats)
  cumulativeTokensSaved: number;
  cumulativeCostSaved: number;
  cumulativeQueries: number;
  
  // Active states
  recentQueries: QueryHistoryItem[];
  activeQueryId: string | null;
  currentExecution: ExecutionState | null;

  // Setters/Actions
  setSystemStatus: (status: 'healthy' | 'degraded', checks?: any) => void;
  updateStats: (stats: Partial<AppState>) => void;
  addQueryToHistory: (query: QueryHistoryItem) => void;
  setActiveQueryId: (id: string | null) => void;
  setExecutionState: (state: ExecutionState | null) => void;
  updateNodeStatus: (nodeId: string, status: Partial<DAGNodeStatus>) => void;
  addSavings: (tokensSaved: number, costSaved: number) => void;
}

// Initial session values (to show progress on first load)
const initialHistory: QueryHistoryItem[] = [
  {
    id: "q-74e2d949",
    query_text: "SELECT COUNT(*), region FROM user_activities WHERE duration > 300 GROUP BY region",
    query_type: "TEMPORAL_FACTUAL",
    semantic_complexity: 0.82,
    retrieval_cost: "$0.0042",
    reasoning_depth: 4,
    entities: ["user_activities", "region", "duration"],
    domains: ["analytics", "activity_log"],
    token_budget: 16000,
    latency_budget_ms: 3000,
    created_at: new Date(Date.now() - 1000 * 60 * 12).toISOString(),
    latency_ms: 1840,
    cache_hit: false,
    tokensSaved: 14500,
    costSaved: 0.0210
  },
  {
    id: "q-b6019590",
    query_text: "Find overlapping authorization protocols between OAuth2 and AWS Cognito schemas",
    query_type: "CROSS_DOMAIN_REASONING",
    semantic_complexity: 0.74,
    retrieval_cost: "$0.0028",
    reasoning_depth: 3,
    entities: ["OAuth2 service", "Cognito endpoints", "authorization"],
    domains: ["auth", "security"],
    token_budget: 8000,
    latency_budget_ms: 2000,
    created_at: new Date(Date.now() - 1000 * 60 * 45).toISOString(),
    latency_ms: 920,
    cache_hit: true,
    tokensSaved: 6800,
    costSaved: 0.0102
  }
];

export const useStore = create<AppState>((set) => ({
  systemStatus: 'healthy',
  kafkaLag: 12,
  activeWorkers: 3,
  queueDepth: 0,
  queriesToday: 142,
  avgLatency: 1420,
  cacheHitPercentage: 34.2,
  
  // Start with pre-accumulated demo savings
  cumulativeTokensSaved: 21300,
  cumulativeCostSaved: 0.0312,
  cumulativeQueries: 2,

  recentQueries: initialHistory,
  activeQueryId: null,
  currentExecution: null,

  setSystemStatus: (status, checks) => set({ systemStatus: status }),
  updateStats: (stats) => set((state) => ({ ...state, ...stats })),
  addQueryToHistory: (query) => set((state) => ({
    recentQueries: [query, ...state.recentQueries].slice(0, 10)
  })),
  setActiveQueryId: (id) => set({ activeQueryId: id }),
  setExecutionState: (execution) => set({ currentExecution: execution }),
  updateNodeStatus: (nodeId, statusDetails) => set((state) => {
    if (!state.currentExecution) return state;
    const existingNode = state.currentExecution.nodes[nodeId] || { node_id: nodeId, node_type: 'unknown', status: 'pending' };
    const updatedNodes = {
      ...state.currentExecution.nodes,
      [nodeId]: { ...existingNode, ...statusDetails }
    };
    return {
      currentExecution: {
        ...state.currentExecution,
        nodes: updatedNodes
      }
    };
  }),
  addSavings: (tokensSaved, costSaved) => set((state) => ({
    cumulativeTokensSaved: state.cumulativeTokensSaved + tokensSaved,
    cumulativeCostSaved: state.cumulativeCostSaved + costSaved,
    cumulativeQueries: state.cumulativeQueries + 1
  }))
}));

export default useStore;
