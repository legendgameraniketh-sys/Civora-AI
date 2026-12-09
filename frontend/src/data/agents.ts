import { Building2, Landmark, Leaf, Sparkles, Users, type LucideIcon } from "lucide-react";
import type { AgentId } from "../lib/types";

export interface AgentDef {
  id: AgentId;
  name: string;
  short: string;
  color: string;
  icon: LucideIcon;
  focus: string[];
  role: string;
}

export const AGENTS: AgentDef[] = [
  {
    id: "citizen",
    name: "Citizen Representative",
    short: "Citizen",
    color: "#d97706",
    icon: Users,
    focus: ["Public safety", "Traffic congestion", "Noise pollution", "Displacement", "Public facilities", "Quality of life"],
    role: "Analyses effects on residents, raises public concerns and suggests citizen-friendly alternatives.",
  },
  {
    id: "environment",
    name: "Environmental Protection",
    short: "Environment",
    color: "#059669",
    icon: Leaf,
    focus: ["Deforestation", "Air & water pollution", "Biodiversity", "Wildlife habitats", "Soil erosion", "Sustainability"],
    role: "Evaluates ecological damage, identifies risks and recommends mitigation measures.",
  },
  {
    id: "business",
    name: "Business & Economic",
    short: "Business",
    color: "#7c3aed",
    icon: Building2,
    focus: ["Local business", "Employment", "Business disruption", "Economic growth", "Property impact", "Investment returns"],
    role: "Evaluates economic benefits and losses, and negotiates economic trade-offs.",
  },
  {
    id: "government",
    name: "Government & Infrastructure",
    short: "Government",
    color: "#2563eb",
    icon: Landmark,
    focus: ["Budget", "Regulations", "Feasibility", "Infrastructure needs", "Timeline", "Long-term benefit"],
    role: "Evaluates financial and technical feasibility and regulatory constraints.",
  },
  {
    id: "adaptive",
    name: "Adaptive Local Context",
    short: "Adaptive",
    color: "#db2777",
    icon: Sparkles,
    focus: ["Selected per project", "Location-specific", "Missing stakeholder"],
    role: "Identifies the most relevant missing stakeholder perspective for this specific project and location.",
  },
];

export const agentById = (id: AgentId) => AGENTS.find((a) => a.id === id)!;

/**
 * Rule-based preview of the adaptive perspective. The real selection is made by the
 * backend AI agent; this only gives an instant hint in the UI.
 */
export function previewAdaptivePerspective(text: string, type: string): { perspective: string; reason: string } {
  const t = `${text} ${type}`.toLowerCase();
  const rules: [RegExp, string, string][] = [
    [/river|lake|wetland|estuary|creek|canal/, "Water Resources & Aquatic Ecosystem", "Project interacts with a water body."],
    [/school|college|university|student/, "Student Safety & Pedestrians", "Educational institutions are nearby."],
    [/hospital|clinic|health/, "Healthcare Accessibility", "Healthcare facilities are nearby."],
    [/farm|agri|crop|paddy|irrigation/, "Agricultural Impact", "Farmland is in or near the project area."],
    [/heritage|monument|temple|fort|historic/, "Heritage Preservation", "Historic or heritage sites are nearby."],
    [/wildlife|forest|sanctuary|reserve|corridor/, "Wildlife Conservation", "Wildlife habitat is nearby."],
    [/village|resettle|displace|dam|reservoir/, "Displacement & Rehabilitation", "Communities may need resettlement."],
  ];
  for (const [re, p, r] of rules) if (re.test(t)) return { perspective: p, reason: r };
  return { perspective: "Accessibility & Inclusive Design", reason: "No specific sensitive feature detected; default inclusive-design view." };
}
