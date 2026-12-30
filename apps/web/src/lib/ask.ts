import { apiRequest } from "./api";
import type {
  Evaluation,
  EvaluationStatus,
  FollowUpQuestion,
  PossibleCause,
  TriageResult,
} from "./cases";

export const MAX_QUESTION = 500;
/** The API checks every earlier question again, so one conversation has a fixed length. */
export const MAX_TURNS = 10;

export interface AskMatch extends PossibleCause {
  seen_before: boolean;
}

export interface AskAnswer {
  vehicle: { id: string; label: string; mileage_km: number | null; variant_verified: boolean };
  status: EvaluationStatus;
  answer_source: "local";
  reply: string[];
  next_step: string;
  safety: Evaluation["safety"] & Pick<TriageResult, "safe_stop" | "safe_checks">;
  matches: AskMatch[];
  questions: FollowUpQuestion[];
  disclaimer: string;
  engine_version: string;
  kb_version: string | null;
}

export interface AskRequest {
  question: string;
  history: string[];
  answers: Record<string, string>;
}

export const askApi = {
  ask: (vehicleId: string, body: AskRequest) =>
    apiRequest<AskAnswer>(`/vehicles/${encodeURIComponent(vehicleId)}/ask`, {
      method: "POST",
      body,
    }),
};
