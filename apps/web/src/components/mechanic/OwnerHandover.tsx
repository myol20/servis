"use client";

import { useState, type FormEvent } from "react";
import { AssignmentBadge } from "@/components/status";
import { Alert, Badge, Button, Card, EmptyState, Switch } from "@/components/ui";
import { ErrorCard, LinkButton } from "@/components/vehicles/shared";
import { formatDate } from "@/lib/cases";
import { ownerHandoverApi, type OwnerAssignment, type ShareScope } from "@/lib/mechanic";
import { useResource } from "@/lib/useResource";
import { MessageThread } from "./MessageThread";
import { FeedbackAlert, OutcomeSummary, useAction } from "./shared";

const grantedScopes = (item: OwnerAssignment) =>
  item.shares.filter((share) => share.granted).map((share) => share.scope);

function ShareForm({
  item,
  onChange,
}: {
  item: OwnerAssignment;
  onChange: (next: OwnerAssignment) => void;
}) {
  const current = grantedScopes(item);
  const [selected, setSelected] = useState<ShareScope[]>(current);
  const action = useAction();
  const changed =
    selected.length !== current.length || selected.some((scope) => !current.includes(scope));

  function save(scopes: ShareScope[]) {
    void action.run(async () => {
      const next = await ownerHandoverApi.share(item, scopes);
      onChange(next);
      setSelected(grantedScopes(next));
      return scopes.length
        ? "Paylaşım izinleriniz kaydedildi."
        : "Tüm paylaşım izinleri geri alındı. Ustanın erişimi kapandı.";
    });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    save(selected);
  }

  return (
    <Card title="Paylaşım izinleri">
      <p className="text-ink-muted">
        {item.mechanic_name} yalnızca işaretlediğiniz bilgileri görür. İzni istediğiniz zaman geri
        alabilirsiniz.
      </p>
      {current.length === 0 && (
        <Alert title="Paylaşım kapalı">Usta şu anda bu vakayı göremiyor.</Alert>
      )}
      <form className="flex flex-col gap-space-sm" onSubmit={submit}>
        <fieldset className="flex flex-col gap-space-sm" disabled={action.busy}>
          <legend className="sr-only">Paylaşılacak bilgiler</legend>
          {item.shares.map((share) => (
            <label
              key={share.scope}
              className="flex cursor-pointer flex-row-reverse items-center justify-between gap-space-md rounded-control border border-surface-border bg-surface-muted p-space-sm"
            >
              <Switch
                aria-label={share.label}
                aria-describedby={`${item.id}-${share.scope}`}
                checked={selected.includes(share.scope)}
                disabled={!item.active && !share.granted}
                onChange={(event) =>
                  setSelected((prev) =>
                    event.target.checked
                      ? [...prev, share.scope]
                      : prev.filter((scope) => scope !== share.scope),
                  )
                }
              />
              <span className="min-w-0">
                <span className="flex flex-wrap items-center gap-space-xs font-medium">
                  {share.label}
                  <Badge tone={share.granted ? "success" : "neutral"}>
                    {share.granted ? "Paylaşılıyor" : "Kapalı"}
                  </Badge>
                </span>
                <span
                  id={`${item.id}-${share.scope}`}
                  className="block text-caption text-ink-muted"
                >
                  {share.description}
                </span>
              </span>
            </label>
          ))}
        </fieldset>
        <div className="flex flex-wrap gap-space-sm">
          <Button
            type="submit"
            disabled={!changed}
            state={action.busy ? "loading" : "idle"}
            stateMessage="Kaydediliyor…"
          >
            İzinleri kaydet
          </Button>
          {current.length > 0 && (
            <Button variant="danger" disabled={action.busy} onClick={() => save([])}>
              Tüm izinleri geri al
            </Button>
          )}
        </div>
      </form>
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}

function OutcomeReview({
  item,
  onChange,
}: {
  item: OwnerAssignment;
  onChange: (next: OwnerAssignment) => void;
}) {
  const action = useAction();
  const outcome = item.outcome;

  function decide(decision: "confirm" | "dispute") {
    void action.run(async () => {
      onChange(await ownerHandoverApi.decide(item, decision));
      return decision === "confirm"
        ? "Onarım sonucunu teyit ettiniz."
        : "İtirazınız kaydedildi. Sonuç teyit edilmedi.";
    });
  }

  if (!outcome) {
    return (
      <Card title="Onarım sonucu">
        <p className="text-ink-muted">Usta henüz onarım sonucu girmedi.</p>
      </Card>
    );
  }
  const pending = !outcome.customer_confirmed && !outcome.customer_disputed_at;
  return (
    <Card title="Onarım sonucu">
      <OutcomeSummary outcome={outcome} />
      {outcome.customer_confirmed && (
        <Alert title="Teyit edildi" tone="success">
          Bu sonuç vaka geçmişinize teyitli olarak işlendi.
        </Alert>
      )}
      {outcome.customer_disputed_at && (
        <Alert title="İtiraz edildi" tone="warning">
          Bu sonuç teyit edilmemiş olarak saklanır.
        </Alert>
      )}
      {pending && (
        <>
          <p className="text-ink-muted">
            Sonuç sizin teyidiniz olmadan onaylanmış sayılmaz.
            {outcome.resolved && " Teyit ederseniz vaka kapatılır."}
          </p>
          <div className="flex flex-wrap gap-space-sm">
            <Button
              state={action.busy ? "loading" : "idle"}
              stateMessage="Kaydediliyor…"
              onClick={() => decide("confirm")}
            >
              Sonucu teyit et
            </Button>
            <Button variant="secondary" disabled={action.busy} onClick={() => decide("dispute")}>
              Sonuca itiraz et
            </Button>
          </div>
        </>
      )}
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
    </Card>
  );
}

function Assignment({ initial }: { initial: OwnerAssignment }) {
  const [item, setItem] = useState(initial);
  return (
    <article className="flex flex-col gap-space-md" aria-label={`${item.mechanic_name} ataması`}>
      <Card title={item.mechanic_name}>
        <p className="text-caption text-ink-muted">
          {item.branch_name} · {formatDate(item.assigned_at)}
        </p>
        <AssignmentBadge status={item.status} />
        {!item.mechanic_verified && item.active && (
          <Alert title="Usta doğrulaması etkin değil" tone="warning">
            Bu usta şu anda vakanıza erişemiyor.
          </Alert>
        )}
      </Card>
      {(item.active || grantedScopes(item).length > 0) && (
        <ShareForm item={item} onChange={setItem} />
      )}
      {item.status !== "offered" && item.status !== "declined" && (
        <MessageThread channel={ownerHandoverApi.messages(item)} canSend={item.can_message} />
      )}
      {(item.active || item.outcome) && <OutcomeReview item={item} onChange={setItem} />}
    </article>
  );
}

export function OwnerHandover({ caseId }: { caseId: string }) {
  const resource = useResource(`handover-${caseId}`, (signal) =>
    ownerHandoverApi.assignments(caseId, signal),
  );
  const back = (
    <LinkButton href={`/vakalar/${encodeURIComponent(caseId)}`} variant="secondary">
      Vakaya dön
    </LinkButton>
  );
  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Usta bilgileri yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return (
      <>
        {back}
        <ErrorCard message={resource.error} onRetry={resource.reload} />
      </>
    );
  }
  return (
    <div className="flex flex-col gap-space-md">
      {back}
      {resource.data.length === 0 ? (
        <EmptyState
          title="Henüz usta atanmadı"
          description="Randevu talebinize servis tarafından bir usta atandığında burada görünür."
          action={
            <LinkButton href={`/servisler?vaka=${encodeURIComponent(caseId)}`}>
              Servis bul
            </LinkButton>
          }
        />
      ) : (
        resource.data.map((item) => <Assignment key={item.id} initial={item} />)
      )}
    </div>
  );
}
