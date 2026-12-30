"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  useId,
  useRef,
  useState,
  type FocusEvent,
  type FormEvent,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { HealthBadge } from "@/components/ApiStatus";
import { LevelBadge } from "@/components/cases/TriageView";
import { Icon } from "@/components/ui";
import { StatusBadge } from "@/components/vehicles/shared";
import { caseApi } from "@/lib/cases";
import { useResource } from "@/lib/useResource";
import { vehicleApi, vehicleTitle, type User, type Vehicle } from "@/lib/vehicles";
import { Brand, pagesFor } from "./Navigation";

const LIMIT = 5;
const POPOVER =
  "absolute z-40 mt-space-2xs max-h-96 overflow-y-auto rounded-card border border-surface-border bg-surface p-space-xs shadow-xl";
const ITEM =
  "flex min-h-11 items-center justify-between gap-space-sm rounded-control px-space-sm py-space-xs hover:bg-surface-raised";

/** Closes a popover on Escape or when focus leaves it. */
function dismissible(close: () => void) {
  return {
    onKeyDown: (event: KeyboardEvent) => {
      if (event.key === "Escape") close();
    },
    onBlur: (event: FocusEvent<HTMLElement>) => {
      if (!event.currentTarget.contains(event.relatedTarget)) close();
    },
  };
}

interface Result {
  href: string;
  label: string;
  badge?: ReactNode;
}

function QuickSearch({
  user,
  owner,
  vehicles,
}: {
  user: User;
  owner: boolean;
  vehicles: Vehicle[];
}) {
  const inputId = useId();
  const resultsRef = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [used, setUsed] = useState(false);
  // Cases are only needed once the user starts searching.
  const cases = useResource(owner && used ? "search-cases" : null, caseApi.list);

  const needle = query.trim().toLocaleLowerCase("tr");
  const matches = (text: string) => text.toLocaleLowerCase("tr").includes(needle);
  const names = new Map(vehicles.map((vehicle) => [vehicle.id, vehicleTitle(vehicle)]));

  const groups: { title: string; items: Result[] }[] = [
    {
      title: "Araçlar",
      items: vehicles
        .filter((vehicle) =>
          matches(
            [
              vehicleTitle(vehicle),
              vehicle.variant?.make_name,
              vehicle.variant?.model_name,
              vehicle.plate_masked,
            ].join(" "),
          ),
        )
        .map((vehicle) => ({
          href: `/araclar/${encodeURIComponent(vehicle.id)}`,
          label: vehicleTitle(vehicle),
          badge: <StatusBadge status={vehicle.variant_status} />,
        })),
    },
    {
      title: "Vakalar",
      items: (cases.data ?? [])
        .map((item) => ({
          href: `/vakalar/${encodeURIComponent(item.id)}`,
          label: `${names.get(item.vehicle_id) ?? "Araç"} · ${item.description ?? "Belirti bildirimi"}`,
          badge: <LevelBadge level={item.severity} />,
        }))
        .filter((item) => matches(item.label)),
    },
    {
      title: "Sayfalar",
      items: pagesFor(user).filter((item) => matches(item.label)),
    },
  ].filter((group) => group.items.length > 0);

  function submit(event: FormEvent) {
    event.preventDefault();
    resultsRef.current?.querySelector("a")?.click();
  }

  return (
    <form
      role="search"
      onSubmit={submit}
      className="relative w-full lg:order-first lg:max-w-md"
      {...dismissible(() => setOpen(false))}
    >
      <label htmlFor={inputId} className="sr-only">
        Hızlı arama
      </label>
      <Icon
        name="search"
        className="pointer-events-none absolute top-1/2 left-space-sm -translate-y-1/2 text-ink-muted"
      />
      <input
        id={inputId}
        type="search"
        autoComplete="off"
        placeholder={owner ? "Araç, vaka veya sayfa bul" : "Sayfa bul"}
        value={query}
        onFocus={() => {
          setUsed(true);
          setOpen(true);
        }}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        className="min-h-11 w-full rounded-control border border-surface-control bg-surface py-space-xs pr-space-sm pl-10 text-ink placeholder:text-ink-muted"
      />
      {open && needle && (
        <div ref={resultsRef} className={`${POPOVER} inset-x-0`}>
          {groups.map((group) => (
            <div key={group.title}>
              <p className="px-space-sm pt-space-xs text-caption font-semibold text-ink-muted">
                {group.title}
              </p>
              <ul>
                {group.items.slice(0, LIMIT).map((item) => (
                  <li key={item.href}>
                    <Link href={item.href} className={ITEM} onClick={() => setOpen(false)}>
                      <span className="min-w-0 truncate">{item.label}</span>
                      {item.badge}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {groups.length === 0 && (
            <p role="status" className="p-space-sm text-ink-muted">
              Eşleşen kayıt yok.
            </p>
          )}
        </div>
      )}
    </form>
  );
}

function VehiclePicker({ vehicles }: { vehicles: Vehicle[] }) {
  const pathname = usePathname() ?? "";
  const listId = useId();
  const [open, setOpen] = useState(false);
  const current = vehicles.find(
    (vehicle) => pathname === `/araclar/${encodeURIComponent(vehicle.id)}`,
  );
  return (
    <div className="sm:relative" {...dismissible(() => setOpen(false))}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        onClick={() => setOpen((value) => !value)}
        className="flex min-h-11 items-center gap-space-xs rounded-control border border-surface-border bg-surface px-space-sm font-medium hover:border-surface-control"
      >
        <Icon name="car" className="text-ink-muted" />
        <span className="max-w-16 truncate min-[360px]:max-w-24 sm:max-w-40">
          {current ? vehicleTitle(current) : "Araç seç"}
        </span>
        <Icon name="chevron" className="size-4 text-ink-muted" />
      </button>
      {open && (
        <div
          id={listId}
          className={`${POPOVER} right-space-md w-80 max-w-[calc(100vw-2rem)] sm:right-0`}
        >
          <ul>
            {vehicles.map((vehicle) => (
              <li key={vehicle.id}>
                <Link
                  href={`/araclar/${encodeURIComponent(vehicle.id)}`}
                  aria-current={vehicle === current ? "true" : undefined}
                  className={ITEM}
                  onClick={() => setOpen(false)}
                >
                  <span className="min-w-0 truncate">{vehicleTitle(vehicle)}</span>
                  <StatusBadge status={vehicle.variant_status} />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function TopBar({ user, onLogout }: { user: User | null; onLogout: () => void }) {
  const owner = user?.roles.includes("vehicle_owner") ?? false;
  // A failure here must not disturb the page; the page itself reports loading errors.
  const vehicles = useResource(owner ? "shell-vehicles" : null, vehicleApi.list);
  const items = vehicles.data ?? [];
  return (
    <header className="relative z-20 flex flex-wrap items-center gap-space-sm border-b border-surface-border bg-surface-muted px-space-md py-space-xs lg:sticky lg:top-0 lg:min-h-16 lg:flex-nowrap lg:px-space-xl">
      <div className="lg:hidden">
        <Brand compact />
      </div>
      <div className="ml-auto flex items-center gap-space-xs">
        <HealthBadge />
        {items.length > 0 && <VehiclePicker vehicles={items} />}
        {user && (
          <button
            type="button"
            onClick={onLogout}
            aria-label="Çıkış"
            className="flex size-11 items-center justify-center rounded-control text-ink-muted hover:bg-surface-raised hover:text-ink lg:hidden"
          >
            <Icon name="logout" />
          </button>
        )}
      </div>
      {user && <QuickSearch user={user} owner={owner} vehicles={items} />}
    </header>
  );
}
