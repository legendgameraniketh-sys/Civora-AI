/**
 * DEMO DATA — a fictional sample project used to preview the UI before the
 * AI backend is connected. Nothing here is real-world or AI-generated output.
 * The UI labels this data as "Demo" wherever it is shown.
 */
import type { Feedback, Negotiation, Project } from "../lib/types";

export const DEMO_PROJECT: Project = {
  id: "demo-bridge",
  name: "Northbank River Bridge (Demo)",
  type: "Bridge / Flyover",
  location: "Demo City — Northbank to Old Market, across the Vela River",
  description:
    "A 4-lane, 620 m road bridge with a footpath connecting the Northbank residential area to the Old Market district. A government primary school is 300 m from the north landing.",
  objectives: "Cut the 9 km detour to 1.2 km, ease congestion on the Old Market bridge, and improve emergency access.",
  budget: "₹410 crore",
  duration: "30 months",
  area: "6.8 hectares (including approach roads)",
  affected: "≈ 3,200 residents, 140 market stalls",
  environment: "Riverbank mangrove patch (0.9 ha) near the south landing. The river is a seasonal fish breeding area from June to September.",
  files: ["DPR_Northbank_Bridge_demo.pdf", "site_map_demo.png", "traffic_survey_demo.csv"],
  createdAt: "2026-12-01T10:00:00Z",
  status: "analysed",
  recommendation: "conditional",
  demo: true,
};

export const DEMO_FEEDBACK: Feedback[] = [
  { id: "f1", projectId: "demo-bridge", locality: "Northbank", category: "Public safety", description: "Children walk to the school along the planned approach road. There is no safe crossing.", suggestions: "Add a signalised crossing and a footbridge.", createdAt: "2026-12-02T09:10:00Z" },
  { id: "f2", projectId: "demo-bridge", locality: "Old Market", category: "Business impact", description: "Stall owners near the south landing fear eviction during construction.", suggestions: "Temporary relocation inside the market.", createdAt: "2026-12-02T11:30:00Z" },
  { id: "f3", projectId: "demo-bridge", locality: "Riverside Colony", category: "Environment", description: "The mangrove patch is where fishermen catch juveniles. It should not be cut.", suggestions: "Shift the alignment.", createdAt: "2026-12-03T08:45:00Z" },
  { id: "f4", projectId: "demo-bridge", locality: "Northbank", category: "Noise", description: "Please do not allow piling work at night. Many elderly people live here.", suggestions: "Daytime-only work near houses.", createdAt: "2026-12-03T17:20:00Z" },
  { id: "f5", projectId: "demo-bridge", locality: "Northbank", category: "Public safety", description: "There is no safe crossing for school kids near the new road.", suggestions: "Speed limits near the school.", createdAt: "2026-12-04T07:55:00Z" },
  { id: "f6", projectId: "demo-bridge", locality: "Old Market", category: "Traffic", description: "Traffic diversions during construction will choke the market road.", suggestions: "Publish a diversion plan early.", createdAt: "2026-12-04T13:05:00Z" },
];

const s = (c: number, e: number, b: number, g: number, a: number) => ({ citizen: c, environment: e, business: b, government: g, adaptive: a });

export const DEMO_NEGOTIATION: Negotiation = {
  projectId: "demo-bridge",
  status: "completed",
  demo: true,
  adaptivePerspective: "Water Resources & Aquatic Ecosystem",
  adaptiveReason:
    "The bridge crosses a river used as a seasonal fish breeding area, and the mangrove patch sits at the south landing. None of the four core agents focuses on river hydrology and aquatic life.",
  assumptions: [
    "The traffic figures come from the uploaded survey CSV (demo) and have not been independently verified.",
    "No geotechnical report was provided. Pier foundation costs are an assumption.",
    "The fish breeding season (Jun–Sep) comes from the environmental notes in the project form.",
  ],
  rounds: [
    {
      n: 1, title: "Independent Evaluation", summary: "Each agent scored the original proposal independently.",
      scores: s(62, 41, 78, 74, 45),
      messages: [
        { agent: "citizen", kind: "assessment", text: "The project cuts travel time a lot, but the north approach passes a primary school without safe crossings. Score: 62.", evidence: "Citizen feedback f1, f5 (2 similar reports)" },
        { agent: "environment", kind: "assessment", text: "The south landing removes about 0.9 ha of mangrove, and in-river piling overlaps the breeding season. Score: 41.", evidence: "Project form: environmental information" },
        { agent: "business", kind: "assessment", text: "Better market access and around 1,100 construction jobs, but 140 stalls face disruption. Score: 78.", evidence: "Project form: affected population" },
        { agent: "government", kind: "assessment", text: "The plan is technically feasible within ₹410 cr, but the geotechnical data is missing. Score: 74.", evidence: "DPR (demo), budget field" },
        { agent: "adaptive", kind: "assessment", text: "Pier spacing and the timing of piling work directly affect fish breeding and river flow. Score: 45.", evidence: "Environmental information; site map (demo)" },
      ],
    },
    {
      n: 2, title: "Concern Identification", summary: "Agents stated their main concerns and supporting evidence.",
      scores: s(62, 41, 78, 74, 45),
      messages: [
        { agent: "citizen", kind: "concern", text: "Student pedestrian safety on the north approach. Night-time noise during piling.", evidence: "Feedback f1, f4, f5" },
        { agent: "environment", kind: "concern", text: "Permanent loss of mangrove. Silt runoff during construction.", evidence: "Environmental information" },
        { agent: "business", kind: "concern", text: "Eviction of stalls near the south landing with no relocation plan.", evidence: "Feedback f2" },
        { agent: "government", kind: "concern", text: "The schedule risks slipping if construction windows are restricted. The geotechnical survey is missing.", evidence: "Duration field: 30 months" },
        { agent: "adaptive", kind: "concern", text: "In-river works from June to September would disturb the breeding season.", evidence: "Environmental information" },
      ],
    },
    {
      n: 3, title: "Cross-Agent Questions", summary: "Agents challenged each other's assumptions.",
      scores: s(62, 41, 78, 74, 45),
      messages: [
        { agent: "environment", to: "government", kind: "question", text: "Was a downstream alignment that avoids the mangrove patch evaluated?" },
        { agent: "government", to: "adaptive", kind: "question", text: "Would a full seasonal ban push the project beyond 30 months?" },
        { agent: "citizen", to: "business", kind: "question", text: "Does the 1,100-job estimate include local hiring, or mostly outside contractors?" },
        { agent: "business", to: "citizen", kind: "question", text: "Would residents accept night work if it shortened the diversion period?" },
        { agent: "adaptive", to: "environment", kind: "question", text: "Is mangrove compensation planting acceptable if the alignment cannot shift?" },
      ],
    },
    {
      n: 4, title: "Counterarguments", summary: "Agents responded to the questions and defended their positions.",
      scores: s(63, 43, 77, 73, 47),
      messages: [
        { agent: "government", to: "environment", kind: "answer", text: "The DPR mentions a 40 m downstream option. It adds about ₹12 cr but was not assessed in detail.", evidence: "DPR (demo), alternatives section" },
        { agent: "adaptive", to: "government", kind: "answer", text: "A ban only on in-river piling, not on all works, adds about 3–4 months if land-side works continue." },
        { agent: "business", to: "citizen", kind: "answer", text: "There is no local-hiring commitment in the documents. This is unknown, not assumed." },
        { agent: "citizen", to: "business", kind: "answer", text: "No. Residents' feedback explicitly opposes night piling (f4). The noise impact on elderly residents outweighs the time saved." },
        { agent: "environment", to: "adaptive", kind: "answer", text: "Only as a last resort, at 3:1 replanting with 5-year monitoring. Avoiding the patch is strongly preferred." },
      ],
    },
    {
      n: 5, title: "Solution Proposals", summary: "Each agent proposed improvements.",
      scores: s(64, 45, 77, 73, 49),
      messages: [
        { agent: "environment", kind: "proposal", proposalId: "P1", text: "P1 — Shift the south landing 40 m downstream to avoid the mangrove patch." },
        { agent: "adaptive", kind: "proposal", proposalId: "P2", text: "P2 — No in-river piling during June–September. Land-side works continue." },
        { agent: "citizen", kind: "proposal", proposalId: "P3", text: "P3 — A signalised school-zone crossing, a 30 km/h limit and a protected footpath on the north approach." },
        { agent: "government", kind: "proposal", proposalId: "P4", text: "P4 — Allow night-time piling to recover time lost to P2." },
        { agent: "business", kind: "proposal", proposalId: "P5", text: "P5 — Temporary in-market relocation of affected stalls, plus a compensation fund." },
      ],
    },
    {
      n: 6, title: "Conflict Resolution", summary: "Conflicts between P2 and P4 (timeline vs noise) were negotiated.",
      scores: s(66, 52, 78, 72, 55),
      messages: [
        { agent: "government", to: "citizen", kind: "compromise", text: "If P4 is dropped, can we use extended daytime shifts (7am–8pm) instead?" },
        { agent: "citizen", to: "government", kind: "compromise", text: "Acceptable if the noise limits are monitored and published weekly." },
        { agent: "environment", to: "government", kind: "compromise", text: "P1's ₹12 cr cost is less than the expected cost of mangrove compensation and monitoring." },
        { agent: "business", to: "adaptive", kind: "compromise", text: "Schedule market-side works in the monsoon window, when river works pause, so they move in parallel." },
        { agent: "adaptive", kind: "compromise", text: "I support scheduling land-side and market-side works during the breeding-season pause." },
      ],
    },
    {
      n: 7, title: "Proposal Voting", summary: "Agents voted on each proposal. P4 was rejected and the rest accepted.",
      scores: s(70, 58, 80, 74, 60),
      messages: [
        { agent: "citizen", kind: "vote", text: "Accept P1, P2, P3, P5. Reject P4 (night noise near homes)." },
        { agent: "environment", kind: "vote", text: "Accept P1, P2, P3, P5. Reject P4 (night lighting disturbs the riverbank)." },
        { agent: "business", kind: "vote", text: "Accept all. P4 shortens the disruption period." },
        { agent: "government", kind: "vote", text: "Accept all, but P2 is accepted conditionally on the extended day shifts." },
        { agent: "adaptive", kind: "vote", text: "Accept P1, P2, P3, P5. Reject P4." },
      ],
    },
    {
      n: 8, title: "Score Reassessment", summary: "Agents updated their satisfaction scores for the modified proposal.",
      scores: s(75, 62, 82, 78, 65),
      messages: [
        { agent: "citizen", kind: "score", text: "62 → 75. School safety measures adopted and night piling rejected." },
        { agent: "environment", kind: "score", text: "41 → 62. Mangrove avoided. Silt-runoff controls are still unspecified." },
        { agent: "business", kind: "score", text: "78 → 82. The relocation plan reduces losses for stall owners." },
        { agent: "government", kind: "score", text: "74 → 78. +₹12 cr and +3 months, which is within the contingency." },
        { agent: "adaptive", kind: "score", text: "45 → 65. Breeding-season protection adopted. Pier spacing has not been reviewed." },
      ],
    },
    {
      n: 9, title: "Final Negotiation", summary: "Agents named the remaining risks.",
      scores: s(76, 63, 82, 79, 66),
      messages: [
        { agent: "environment", kind: "final", text: "A silt-curtain and runoff management plan must be part of the contract.", evidence: "Unresolved" },
        { agent: "adaptive", to: "government", kind: "question", text: "Will a hydraulic study confirm that the pier spacing does not obstruct the flood flow?" },
        { agent: "government", to: "adaptive", kind: "answer", text: "Yes. It is mandatory before final design approval and is added to the checklist." },
        { agent: "citizen", kind: "final", text: "A local-hiring commitment is still missing." },
        { agent: "business", kind: "final", text: "I support a local-hiring clause as a recommendation, not a guarantee." },
      ],
    },
    {
      n: 10, title: "Final Consensus & Recommendation", summary: "Final vote: 2 approve, 3 approve with conditions, 0 reject.",
      scores: s(76, 63, 82, 79, 66),
      messages: [
        { agent: "citizen", kind: "vote", vote: "APPROVE WITH CONDITIONS", text: "Conditional on the school-zone measures (P3) and published noise monitoring." },
        { agent: "environment", kind: "vote", vote: "APPROVE WITH CONDITIONS", text: "Conditional on P1, P2 and a silt-management plan." },
        { agent: "business", kind: "vote", vote: "APPROVE", text: "Economic benefits outweigh the remaining risks with P5 in place." },
        { agent: "government", kind: "vote", vote: "APPROVE", text: "Feasible within the revised budget and timeline." },
        { agent: "adaptive", kind: "vote", vote: "APPROVE WITH CONDITIONS", text: "Conditional on the hydraulic study and the seasonal restriction (P2)." },
      ],
    },
  ],
  proposals: [
    { id: "P1", by: "environment", text: "Shift the south landing 40 m downstream to avoid the mangrove patch", status: "accepted", reason: "Cost of +₹12 cr is accepted, and it avoids permanent habitat loss.", votes: { citizen: "ACCEPT", environment: "ACCEPT", business: "ACCEPT", government: "ACCEPT", adaptive: "ACCEPT" } },
    { id: "P2", by: "adaptive", text: "No in-river piling June–September", status: "accepted", reason: "+3 months, offset by running land-side work in parallel.", votes: { citizen: "ACCEPT", environment: "ACCEPT", business: "ACCEPT", government: "ACCEPT", adaptive: "ACCEPT" } },
    { id: "P3", by: "citizen", text: "School-zone crossing, 30 km/h limit, protected footpath", status: "accepted", reason: "Low cost with a high safety benefit.", votes: { citizen: "ACCEPT", environment: "ACCEPT", business: "ACCEPT", government: "ACCEPT", adaptive: "ACCEPT" } },
    { id: "P4", by: "government", text: "Night-time piling to recover the schedule", status: "rejected", reason: "Noise impact on elderly residents and riverbank lighting. Replaced by extended day shifts.", votes: { citizen: "REJECT", environment: "REJECT", business: "ACCEPT", government: "ACCEPT", adaptive: "REJECT" } },
    { id: "P5", by: "business", text: "Temporary in-market relocation and a compensation fund for stalls", status: "accepted", reason: "Reduces economic disruption for 140 stalls.", votes: { citizen: "ACCEPT", environment: "ACCEPT", business: "ACCEPT", government: "ACCEPT", adaptive: "ACCEPT" } },
  ],
  finalVotes: { citizen: "APPROVE WITH CONDITIONS", environment: "APPROVE WITH CONDITIONS", business: "APPROVE", government: "APPROVE", adaptive: "APPROVE WITH CONDITIONS" },
  recommendation: "conditional",
  unresolved: ["Silt-runoff management plan not yet specified", "No local-hiring commitment", "Geotechnical survey not provided"],
  mandatory: ["Environmental clearance for work in the riverbank and mangrove zone", "Hydraulic and flood-flow study before final design approval"],
  scenarios: {
    original: { cost: "₹410 crore", duration: "30 months", risks: 7 },
    improved: { cost: "₹422 crore (+₹12 cr for P1)", duration: "33 months (+3 for P2)", risks: 3 },
  },
  remainingConcerns: {
    citizen: "Local hiring and noise-monitoring enforcement",
    environment: "Silt runoff during construction",
    business: "Compensation fund disbursement timeline",
    government: "Missing geotechnical data may affect the foundation cost",
    adaptive: "Pier spacing pending the hydraulic study",
  },
};
