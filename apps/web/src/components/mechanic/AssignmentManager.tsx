"use client";

import { useState, type FormEvent } from "react";
import { Button, Card, EmptyState, Input, Select } from "@/components/ui";
import { ErrorCard } from "@/components/vehicles/shared";
import { formatDate } from "@/lib/cases";
import {
  assignmentLabels,
  managerApi,
  verificationLabels,
  type BranchAppointment,
  type BranchMechanic,
  type ManagedAssignment,
} from "@/lib/mechanic";
import { appointmentStatusLabels } from "@/lib/services";
import { useResource } from "@/lib/useResource";
import { FeedbackAlert, useAction } from "./shared";

const OPEN = new Set(["offered", "accepted", "in_progress"]);

interface BranchData {
  mechanics: BranchMechanic[];
  appointments: BranchAppointment[];
  assignments: ManagedAssignment[];
}

function AppointmentRow({
  appointment,
  data,
  busy,
  onAssign,
  onCancel,
}: {
  appointment: BranchAppointment;
  data: BranchData;
  busy: boolean;
  onAssign: (mechanicId: string) => void;
  onCancel: (assignmentId: string) => void;
}) {
  const [mechanicId, setMechanicId] = useState("");
  const current = data.assignments.find(
    (a) => a.appointment_id === appointment.id && OPEN.has(a.status),
  );
  const options = data.mechanics
    .filter((m) => m.assignable)
    .map((m) => ({ value: m.mechanic_id, label: m.name }));
  const active = appointment.status === "requested" || appointment.status === "confirmed";

  return (
    <li className="flex flex-col gap-space-xs rounded-control border border-surface-border p-space-sm">
      <p className="font-medium">
        {formatDate(appointment.requested_at)} · {appointmentStatusLabels[appointment.status]}
      </p>
      {appointment.shared_items.map((item) => (
        <p key={item.field} className="text-caption break-words text-ink-muted">
          {item.label}: {item.value}
        </p>
      ))}
      {current ? (
        <>
          <p>
            {current.mechanic_name} · {assignmentLabels[current.status]}
          </p>
          <Button variant="ghost" disabled={busy} onClick={() => onCancel(current.id)}>
            Atamayı iptal et
          </Button>
        </>
      ) : (
        active && (
          <>
            <Select
              label="Atanacak usta"
              value={mechanicId}
              onChange={(event) => setMechanicId(event.target.value)}
              options={options}
              stateMessage={options.length ? undefined : "Atanabilecek doğrulanmış usta yok."}
            />
            <Button disabled={busy || !mechanicId} onClick={() => onAssign(mechanicId)}>
              Ustaya ata
            </Button>
          </>
        )
      )}
    </li>
  );
}

function Branch({ branchId, initial }: { branchId: string; initial: BranchData }) {
  const [data, setData] = useState(initial);
  const [email, setEmail] = useState("");
  const action = useAction();

  async function refreshAssignments() {
    const assignments = await managerApi.assignments(branchId);
    setData((prev) => ({ ...prev, assignments }));
  }

  function link(event: FormEvent) {
    event.preventDefault();
    if (!email.trim()) return;
    void action.run(async () => {
      const member = await managerApi.link(branchId, email.trim());
      setData((prev) => ({ ...prev, mechanics: [...prev.mechanics, member] }));
      setEmail("");
      return `${member.name} şubeye eklendi.`;
    });
  }

  return (
    <div className="flex flex-col gap-space-md">
      <FeedbackAlert feedback={action.feedback} onDismiss={action.dismiss} />
      <Card title="Şube ustaları">
        {data.mechanics.length === 0 ? (
          <p className="text-ink-muted">Bu şubeye bağlı usta yok.</p>
        ) : (
          <ul className="flex flex-col gap-space-xs">
            {data.mechanics.map((member) => (
              <li
                key={member.mechanic_id}
                className="flex flex-wrap items-center justify-between gap-space-xs"
              >
                <span>
                  {member.name} · {verificationLabels[member.verification_status]}
                </span>
                <Button
                  variant="ghost"
                  disabled={action.busy}
                  aria-label={`${member.name} ustasını şubeden çıkar`}
                  onClick={() =>
                    action.run(async () => {
                      await managerApi.unlink(branchId, member.mechanic_id);
                      setData((prev) => ({
                        ...prev,
                        mechanics: prev.mechanics.filter(
                          (m) => m.mechanic_id !== member.mechanic_id,
                        ),
                      }));
                      await refreshAssignments();
                      return "Usta şubeden çıkarıldı.";
                    })
                  }
                >
                  Çıkar
                </Button>
              </li>
            ))}
          </ul>
        )}
        <form className="flex flex-col gap-space-sm" onSubmit={link}>
          <Input
            label="Ustanın e-posta adresi"
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <Button type="submit" variant="secondary" disabled={action.busy}>
            Ustayı şubeye ekle
          </Button>
        </form>
      </Card>
      <Card title="Randevu talepleri">
        {data.appointments.length === 0 ? (
          <p className="text-ink-muted">Bu şubede randevu talebi yok.</p>
        ) : (
          <ul className="flex flex-col gap-space-sm">
            {data.appointments.map((appointment) => (
              <AppointmentRow
                key={appointment.id}
                appointment={appointment}
                data={data}
                busy={action.busy}
                onAssign={(mechanicId) =>
                  action.run(async () => {
                    await managerApi.assign(branchId, appointment.id, mechanicId);
                    await refreshAssignments();
                    return "Vaka ustaya atandı. Araç sahibinin paylaşım onayı bekleniyor.";
                  })
                }
                onCancel={(assignmentId) =>
                  action.run(async () => {
                    await managerApi.cancel(branchId, assignmentId);
                    await refreshAssignments();
                    return "Atama iptal edildi.";
                  })
                }
              />
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

function BranchLoader({ branchId }: { branchId: string }) {
  const resource = useResource(`branch-${branchId}`, async (signal) => {
    const [mechanics, appointments, assignments] = await Promise.all([
      managerApi.mechanics(branchId, signal),
      managerApi.appointments(branchId, signal),
      managerApi.assignments(branchId, signal),
    ]);
    return { mechanics, appointments, assignments };
  });
  if (resource.status === "loading") {
    return <Card state="loading" stateMessage="Şube bilgileri yükleniyor…" />;
  }
  if (resource.status === "error" || !resource.data) {
    return <ErrorCard message={resource.error} onRetry={resource.reload} />;
  }
  return <Branch branchId={branchId} initial={resource.data} />;
}

export function AssignmentManager() {
  const branches = useResource("managed-branches", (signal) => managerApi.branches(signal));
  const [selected, setSelected] = useState("");
  if (branches.status === "loading") {
    return <Card state="loading" stateMessage="Şubeler yükleniyor…" />;
  }
  if (branches.status === "error" || !branches.data) {
    return <ErrorCard message={branches.error} onRetry={branches.reload} />;
  }
  const first = branches.data[0];
  if (!first) {
    return (
      <EmptyState title="Yönettiğiniz şube yok" description="Önce bir servis şubesi oluşturun." />
    );
  }
  const branchId = selected || first.id;
  return (
    <div className="flex flex-col gap-space-md">
      <Select
        label="Şube"
        value={branchId}
        onChange={(event) => setSelected(event.target.value)}
        options={branches.data.map((b) => ({ value: b.id, label: `${b.name} · ${b.district}` }))}
      />
      <BranchLoader key={branchId} branchId={branchId} />
    </div>
  );
}
