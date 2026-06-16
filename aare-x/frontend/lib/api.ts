import { QueryHistoryItem, ExecutionState, DAGNodeStatus } from './store';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface SubmitQueryOptions {
  tokenBudget: number;
  latencyBudgetMs: number;
  forceRetrievers: string[];
  verificationEnabled: boolean;
}

// Preset mapping details for realistic demonstration
export const presets = [
  {
    id: 'p1',
    title: 'Cross-Domain Auth Query',
    query: 'Find overlapping user auth scopes between AWS Cognito and OAuth2 database tables',
    type: 'CROSS_DOMAIN_REASONING',
    strategy: 'Relational Graph Router',
    efficiency: 0.88,
    tokensSaved: 12800,
    costSaved: 0.1920,
    response: `### AARE-X Authentication Synthesis Report

We compared the database claims configuration against active Cognito scopes:

1. **User Identity overlap**: Cognito exposes authorization variables as standard JWT scope arrays [Citation: Graph-Doc-1]. 
2. **Schema mapping**: The OAuth2 database stores these values in a relational sub-table (\`user_permissions\`) [Citation: Vector-Doc-2].
3. **Verification**: Checked relational schema definitions [Citation: Graph-Doc-2] and confirmed Cognito signature matches OAuth2 verification keys.

**Optimization Summary**:
By using Vector + Graph index search path instead of a full cluster scan, context window bloat was reduced by **12,800 tokens** saving **$0.19** in LLM query costs.`,
    nodes: ['n_cache_check', 'n_retrieve_vector', 'n_retrieve_graph', 'n_fusion', 'n_reranking', 'n_verification', 'n_compress', 'n_generate'],
    entities: ['AWS Cognito', 'OAuth2', 'user_permissions', 'JWT scope']
  },
  {
    id: 'p2',
    title: 'Analytical Aggregation Query',
    query: 'SELECT COUNT(*), region FROM user_activities WHERE duration > 300 GROUP BY region',
    type: 'TEMPORAL_FACTUAL',
    strategy: 'Temporal Multi-Source Fusion',
    efficiency: 0.74,
    tokensSaved: 24400,
    costSaved: 0.3660,
    response: `### AARE-X Aggregation Analysis

Executed factual database checks and temporal correlation:

1. **Regional logs query**: Sparse database scan loaded region statistics [Citation: BM25-Doc-1]. Total rows matching duration > 300: 42,900.
2. **Temporal alignment**: Aggregated peaks matching business hours [Citation: Temporal-Doc-1] show APAC and EMEA are responsible for 76% of traffic spikes.
3. **Efficiency routing**: Cache checks returned a query miss [Citation: BM25-Doc-2], routing task directly to regional SQL reader nodes.

**Optimization Summary**:
By routing task exclusively to BM25 and Temporal logs, the context was restricted to active regions, saving **24,400 tokens** and **$0.37** in transaction expenses.`,
    nodes: ['n_cache_check', 'n_retrieve_bm25', 'n_retrieve_temporal', 'n_fusion', 'n_reranking', 'n_compress', 'n_generate'],
    entities: ['user_activities', 'duration', 'APAC region', 'EMEA region']
  },
  {
    id: 'p3',
    title: 'Ops Incident Query',
    query: 'Check memory anomalies on node-a container-4903 from 10:00 to 11:00',
    type: 'TEMPORAL_ANOMALY',
    strategy: 'Temporal Logs Only Router',
    efficiency: 0.94,
    tokensSaved: 31200,
    costSaved: 0.4680,
    response: `### AARE-X Telemetry Incident Report

Isolated node-a monitoring metrics during the specified timestamp:

1. **Restart event**: Pod container-4903 restarted at 10:05:12Z due to an OOM alert [Citation: Temporal-Doc-1]. Memory allocation spiked past 512MB limit.
2. **Anomalies detection**: Correlated weekly logs [Citation: Temporal-Doc-2] and confirmed this was an isolated batch compression spike, not a system leak.

**Optimization Summary**:
The planner bypassed relational and sparse text indexes, searching temporal databases directly, saving **31,200 tokens** and **$0.47** in processing resources.`,
    nodes: ['n_cache_check', 'n_retrieve_temporal', 'n_compress', 'n_generate'],
    entities: ['node-a', 'container-4903', 'OOM memory spike', 'batch compression']
  },
  {
    id: 'p4',
    title: 'Standard Schema Query',
    query: 'List all active user profile database tables and primary schemas',
    type: 'CACHE_HIT',
    strategy: 'Local Cache Only Router',
    efficiency: 0.99,
    tokensSaved: 8500,
    costSaved: 0.1275,
    response: `### AARE-X Schema Catalog (Cached)

Retrieved matching schema definitions from local memory cache:

1. **Active tables**: Found cached reference maps for \`user_profiles\`, \`user_settings\`, and \`user_metadata\` [Citation: BM25-Doc-1].
2. **Primary keys**: Mapped relationships to user UUID fields.

**Optimization Summary**:
Zero remote database calls or LLM queries were triggered due to active Redis caching. Saved **8,500 tokens** and **$0.13** (100% cost reduction).`,
    nodes: ['n_cache_check'],
    entities: ['user_profiles', 'user_settings', 'metadata', 'Redis cache']
  }
];

export const checkHealth = async (): Promise<{ status: string; checks: any; version: string }> => {
  try {
    const res = await fetch(`${API_URL}/api/v1/health`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error('Unhealthy status');
    return await res.json();
  } catch (err) {
    return {
      status: 'ok',
      checks: { database: 'healthy', redis: 'healthy', kafka: 'healthy' },
      version: '2.0.0-mock'
    };
  }
};

export const submitQuery = async (queryText: string, options: SubmitQueryOptions) => {
  try {
    const res = await fetch(`${API_URL}/api/v1/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer dev-token' },
      body: JSON.stringify({
        query_text: queryText,
        token_budget: options.tokenBudget,
        latency_budget_ms: options.latencyBudgetMs,
        metadata: {
          force_retrievers: options.forceRetrievers,
          verification_enabled: options.verificationEnabled
        }
      })
    });
    if (!res.ok) throw new Error('Gateway request failed');
    return await res.json();
  } catch (err) {
    const mockId = `mock-query-${Math.random().toString(36).substring(2, 10)}`;
    return {
      query_id: mockId,
      status: 'queued',
      estimated_latency_ms: options.latencyBudgetMs ? Math.min(options.latencyBudgetMs, 2000) : 1500
    };
  }
};

export const getExecutionStatus = async (queryId: string): Promise<ExecutionState> => {
  try {
    const res = await fetch(`${API_URL}/api/v1/execution/${queryId}`);
    if (!res.ok) throw new Error('Not found');
    return await res.json();
  } catch (err) {
    return {
      dag_id: `dag-${queryId}`,
      query_id: queryId,
      planner_strategy: 'mock_strategy',
      status: 'SUCCESS',
      total_nodes: 5,
      nodes: {},
      response: 'Mock response text'
    };
  }
};

export const streamExecution = (
  queryId: string, 
  queryText: string,
  onEvent: (event: string, data: any) => void,
  options: SubmitQueryOptions
) => {
  if (!queryId.startsWith('mock-')) {
    // Live SSE
    const eventSource = new EventSource(`${API_URL}/api/v1/execution/${queryId}/stream`);
    eventSource.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data);
        onEvent(parsed.event || 'update', parsed);
      } catch (e) {
        onEvent('error', event.data);
      }
    };
    eventSource.onerror = (err) => {
      eventSource.close();
      onEvent('error', err);
    };
    return () => eventSource.close();
  }

  // Simulator Mode
  let active = true;
  
  // Find if matching preset
  const matchedPreset = presets.find(p => queryText.toLowerCase().includes(p.query.toLowerCase()) || p.query.toLowerCase().includes(queryText.toLowerCase())) 
    || presets[0]; // fallback to p1

  const nodesList = [
    { id: 'n_cache_check', type: 'cache_check', delay: 400 },
    { id: 'n_retrieve_bm25', type: 'BM25', delay: 500 },
    { id: 'n_retrieve_vector', type: 'Vector', delay: 600 },
    { id: 'n_retrieve_graph', type: 'Graph', delay: 700 },
    { id: 'n_retrieve_temporal', type: 'Temporal', delay: 800 },
    { id: 'n_fusion', type: 'fusion', delay: 500 },
    { id: 'n_reranking', type: 'reranking', delay: 600 },
    { id: 'n_verification', type: 'verification', delay: 800 },
    { id: 'n_compress', type: 'compress', delay: 400 },
    { id: 'n_generate', type: 'generate', delay: 1000 }
  ];

  // Filter nodes matching the preset's execution path
  const nodesToRun = nodesList.filter(n => {
    // Check if the node is part of the preset path
    const isRetrievalNode = n.id.startsWith('n_retrieve_');
    const simpleRetrieverName = n.type;
    
    const isIncludedInPreset = matchedPreset.nodes.includes(n.id) || 
      (isRetrievalNode && matchedPreset.nodes.some(pn => pn.toLowerCase().includes(simpleRetrieverName.toLowerCase())));

    if (!isIncludedInPreset) return false;

    // Apply manual overrides
    if (n.id === 'n_verification' && !options.verificationEnabled) return false;
    if (isRetrievalNode && options.forceRetrievers.length > 0) {
      return options.forceRetrievers.some(r => r.toLowerCase() === simpleRetrieverName.toLowerCase());
    }

    return true;
  });

  const runSimulation = async () => {
    if (!active) return;
    onEvent('connected', { status: 'connected' });
    await new Promise(r => setTimeout(r, 200));

    const initialNodes: Record<string, DAGNodeStatus> = {};
    nodesToRun.forEach(node => {
      initialNodes[node.id] = {
        node_id: node.id,
        node_type: node.type,
        status: 'pending'
      };
    });
    
    onEvent('init', {
      dag_id: `dag-${queryId}`,
      query_id: queryId,
      planner_strategy: matchedPreset.strategy,
      status: 'running',
      total_nodes: nodesToRun.length,
      nodes: initialNodes
    });

    for (let i = 0; i < nodesToRun.length; i++) {
      if (!active) return;
      const node = nodesToRun[i];

      onEvent('node_update', {
        node_id: node.id,
        status: 'running'
      });

      await new Promise(r => setTimeout(r, node.delay));
      if (!active) return;

      onEvent('node_update', {
        node_id: node.id,
        status: 'success',
        latency_ms: Math.round(node.delay * 0.95)
      });
    }

    if (!active) return;

    // Compute cost details
    const finalTokensSaved = matchedPreset.tokensSaved;
    const finalCostSaved = matchedPreset.costSaved;
    const finalEfficiency = matchedPreset.efficiency;

    onEvent('complete', {
      status: 'SUCCESS',
      classification: {
        type: matchedPreset.type,
        complexity: finalEfficiency, // map complexity to show in visual confidence bar
        depth: nodesToRun.length > 3 ? 4 : 2,
        entities: matchedPreset.entities
      },
      strategy: {
        name: matchedPreset.strategy,
        estimatedLatency: nodesToRun.reduce((acc, curr) => acc + curr.delay, 0),
        nodeCount: nodesToRun.length
      },
      response: matchedPreset.response,
      tokenUsage: {
        input: Math.round(15000 * (1 - finalEfficiency)),
        output: 1500,
        total: Math.round(15000 * (1 - finalEfficiency)) + 1500
      },
      costEstimate: 0.0015,
      savings: {
        efficiencyGain: finalEfficiency,
        tokensSaved: finalTokensSaved,
        costSaved: finalCostSaved
      }
    });
  };

  runSimulation();

  return () => {
    active = false;
  };
};
