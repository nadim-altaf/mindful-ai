export type Role = "student" | "counselor" | "admin";
export type RiskLevel = "Low" | "Moderate" | "High";

export interface SessionUser {
  email: string;
  full_name?: string;
  role: Role;
}

export interface RiskSummary {
  stress_risk: RiskLevel;
  anxiety_risk: RiskLevel;
  depression_risk: RiskLevel;
  confidence: Record<string, number>;
  top_factors: Record<string, Array<{ feature: string; contribution: number; explanation?: string }>>;
  safety_message?: string | null;
}
