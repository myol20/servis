import type { ReactNode } from "react";
import { Spinner } from "./Spinner";
import { resolveStateMessage, StateMessage, type UiState } from "./state";

/** Body of container components (Card, Modal) for each UI state. */
export function StateContent({
  state,
  stateMessage,
  children,
}: {
  state: UiState;
  stateMessage?: string;
  children?: ReactNode;
}) {
  if (state === "loading") {
    return (
      <div className="flex flex-col gap-space-sm">
        <Spinner size="sm" showLabel label={resolveStateMessage(state, stateMessage)} />
        <div aria-hidden="true" className="h-4 w-3/4 rounded bg-surface-muted" />
        <div aria-hidden="true" className="h-4 w-1/2 rounded bg-surface-muted" />
      </div>
    );
  }
  if (state === "error" || state === "empty") {
    return <StateMessage state={state} message={stateMessage} />;
  }
  return (
    <>
      {state === "success" && <StateMessage state={state} message={stateMessage} />}
      {children}
    </>
  );
}
