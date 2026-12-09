export type AgentId = "citizen" | "environment" | "business" | "government" | "adaptive";

export const CONSTRUCTION_TYPES = [
  "Road / Highway",
  "Bridge / Flyover",
  "Dam / Reservoir",
  "Metro / Railway",
  "Residential / Commercial Building",
  "Industrial Development",
  "Smart City Infrastructure",
  "Other",
] as const;

export const FEEDBACK_CATEGORIES = [
  "Traffic",
  "Environment",
  "Public safety",
  "Noise",
  "Business impact",
  "Accessibility",
  "Displacement",
  "Other",
] as const;

export type Recommendation = "supported" | "conditional" | "not_recommended";
export type Vote = "APPROVE" | "APPROVE WITH CONDITIONS" | "REJECT";

export interface Project {
  id: string;
  name: string;
  type: string;
  location: string;
  description: string;
  objectives: string;
  budget: string;
  duration: string;
  area: string;
  affected: string;
  environment: string;
  files: string[];
  createdAt: string;
  status: "submitted" | "analysed";
  recommendation?: Recommendation | null;
  demo?: boolean;
  parentId?: string | null;
  documents?: { id: string; filename: string; kind: string; status: string; chars: number }[];
  geo?: GeoInfo | null;
  latestNegotiation?: { id: string; status: NegotiationStatus } | null;
}

export interface GeoInfo {
  status: string;
  note?: string;
  lat?: number;
  lon?: number;
  display_name?: string;
  radius_m?: number;
  features?: Record<string, string[]>;
}

export type NegotiationStatus = "queued" | "running" | "paused" | "completed" | "failed";

export interface Feedback {
  id: string;
  projectId: string;
  name?: string;
  locality: string;
  category: string;
  description: string;
  suggestions: string;
  attachment?: string | null;
  createdAt: string;
  aiCategory?: string | null;
  duplicateOf?: string | null;
  routedTo?: AgentId[];
}

export interface FeedbackSummary {
  summary: string;
  frequent_issues: { issue: string; count: number; feedback_ids: string[] }[];
  overall_sentiment: string;
  count: number;
  ai?: boolean;
  createdAt?: string;
}

export type MessageKind =
  | "assessment"
  | "concern"
  | "question"
  | "answer"
  | "proposal"
  | "compromise"
  | "vote"
  | "score"
  | "final";

export interface EvidenceRef {
  id: string;
  label: string;
  note: string;
}

export interface Message {
  agent: AgentId;
  to?: AgentId | "all" | null;
  kind: MessageKind;
  text: string;
  evidence?: string | null;
  evidenceRefs?: EvidenceRef[];
  vote?: Vote | "ACCEPT" | "REJECT" | null;
  proposalId?: string | null;
  score?: number | null;
  confidence?: number | null;
}

export interface Round {
  n: number;
  key?: string;
  mode?: "negotiation" | "confirmation";
  title: string;
  summary: string;
  messages: Message[];
  scores: Record<AgentId, number>;
}

export interface Proposal {
  id: string;
  by: AgentId;
  text: string;
  status: "accepted" | "rejected";
  votes: Partial<Record<AgentId, "ACCEPT" | "REJECT">>;
  voteReasons?: Partial<Record<AgentId, string>>;
  reason: string;
}

export interface Synthesis {
  recommendation_text: string;
  key_conditions: string[];
  mandatory_requirements: string[];
  unresolved_objections: string[];
  environmental_and_safety_risks: string[];
  human_review_checklist: string[];
  improved_cost_estimate: string;
  improved_timeline_estimate: string;
}

export interface Negotiation {
  id?: string;
  status?: NegotiationStatus;
  error?: string | null;
  model?: string;
  totalRounds?: number;
  currentRound?: number;
  createdAt?: string;
  finishedAt?: string | null;
  missingInformation?: string[];
  siteSensitivities?: string[];
  synthesis?: Synthesis;
  tally?: Record<Vote, number> | null;
  criticalFlags?: { agent: AgentId; category: string; description: string }[];
  finalVoteDetails?: Partial<Record<AgentId, { vote: Vote; conditions: string[]; rationale: string }>>;
  demo?: boolean;
  projectId: string;
  adaptivePerspective: string;
  adaptiveReason: string;
  rounds: Round[];
  proposals: Proposal[];
  finalVotes: Partial<Record<AgentId, Vote>>;
  recommendation: Recommendation | null;
  unresolved: string[];
  mandatory: string[];
  assumptions: string[];
  remainingConcerns: Partial<Record<AgentId, string>>;
  scenarios: { original: ScenarioFacts; improved: ScenarioFacts } | null;
}

export interface ScenarioFacts {
  cost: string;
  duration: string;
  risks: number;
}
