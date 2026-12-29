export type UiState = "idle" | "loading" | "error" | "empty" | "success";

export interface StateProps {
  state?: UiState;
  stateMessage?: string;
}

export const defaultStateMessages: Record<Exclude<UiState, "idle">, string> = {
  loading: "Yükleniyor…",
  error: "Bir hata oluştu. Lütfen tekrar deneyin.",
  empty: "Gösterilecek içerik yok.",
  success: "İşlem başarıyla tamamlandı.",
};

export function resolveStateMessage(state: UiState, message?: string): string | undefined {
  if (state === "idle") return undefined;
  return message ?? defaultStateMessages[state];
}

export function cn(...classes: Array<string | false | null | undefined>): string {
  return classes.filter(Boolean).join(" ");
}

const toneClasses: Record<Exclude<UiState, "idle">, string> = {
  loading: "text-ink-muted",
  error: "text-danger",
  empty: "text-ink-muted",
  success: "text-success",
};

export function StateMessage({
  id,
  state,
  message,
}: {
  id?: string;
  state: UiState;
  message?: string;
}) {
  if (state === "idle") return null;
  return (
    <p
      id={id}
      role={state === "error" ? "alert" : "status"}
      aria-live={state === "error" ? "assertive" : "polite"}
      className={cn("text-caption", toneClasses[state])}
    >
      {resolveStateMessage(state, message)}
    </p>
  );
}
