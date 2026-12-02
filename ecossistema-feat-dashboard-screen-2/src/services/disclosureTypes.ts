export type ModerationSeverity = "low" | "medium" | "high";

export interface ModerationViolation {
  category: string;
  severity: ModerationSeverity;
  explanation: string;
  snippet?: string;
}

export type LayerStatus =
  | "approved"
  | "rejected"
  | "needs_review"
  | "not_verified"
  | "technical_error";

export interface VisualCategoryScore {
  name: string;
  probability: number;
}

export interface LayerResult {
  status: LayerStatus;
  violations: ModerationViolation[];
  extractedText?: string;
  visualCategories?: VisualCategoryScore[];
  error?: string;
}
