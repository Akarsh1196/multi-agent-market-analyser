/** Who does what, in the order on the page. The labels say honestly what is maths, a model or written by the LLM. */
export const ANALYSTS = [
  { id: "news", name: "News", work: "Finds the main themes in recent headlines.", by: ["LLM"] },
  { id: "fundamentals", name: "Fundamentals", work: "Valuation, growth, debt and margins.", by: ["Maths", "LLM"] },
  { id: "technical", name: "Technical", work: "Trend, moving averages, RSI, support and resistance.", by: ["Maths", "LLM"] },
  { id: "sentiment", name: "Sentiment", work: "The mood of the headlines, good or bad.", by: ["FinBERT", "LLM"] },
  { id: "risk", name: "Risk", work: "Price swings, the biggest fall and beta.", by: ["Maths", "LLM"] },
] as const;

export const MANAGER = {
  id: "manager", name: "Manager", work: "Shows where the five agree and disagree, and writes one summary.", by: ["Rules", "LLM"],
} as const;

export type AnalystId = (typeof ANALYSTS)[number]["id"];
export type AgentId = AnalystId | "manager";
export const AGENT_IDS: AgentId[] = [...ANALYSTS.map((agent) => agent.id), MANAGER.id];
