import { apiBlob, apiRequest } from "./api";

export interface MfaStatus {
  required: boolean;
  enabled: boolean;
  verified: boolean;
}

export interface MfaEnrollment {
  secret: string;
  otpauth_uri: string;
}

export const DELETION_CONFIRMATION = "HESABIMI SIL";

export const accountApi = {
  mfaStatus: (signal?: AbortSignal) => apiRequest<MfaStatus>("/auth/mfa", { signal }),
  enrollMfa: (password: string) =>
    apiRequest<MfaEnrollment>("/auth/mfa/enroll", { method: "POST", body: { password } }),
  confirmMfa: (code: string) =>
    apiRequest<{ recovery_codes: string[] }>("/auth/mfa/confirm", {
      method: "POST",
      body: { code },
    }),
  verifyMfa: (code: string) =>
    apiRequest<void>("/auth/mfa/verify", { method: "POST", body: { code } }),
  exportData: () => apiBlob("/privacy/export"),
  deleteAccount: (password: string) =>
    apiRequest<void>("/privacy/account-deletion", {
      method: "POST",
      body: { password, confirmation: DELETION_CONFIRMATION },
    }),
};
