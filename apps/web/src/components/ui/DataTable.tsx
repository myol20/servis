"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import { Input } from "./Input";
import { Select, type SelectOption } from "./Select";
import { cn } from "./state";

type Direction = "asc" | "desc";
type SortValue = string | number | null;

export interface TableColumn<T> {
  key: string;
  header: string;
  cell: (row: T) => ReactNode;
  /** Makes the column sortable; null values are always listed last. */
  sortValue?: (row: T) => SortValue;
  align?: "right";
  /** Shown as the heading of the card on small screens. */
  primary?: boolean;
}

export interface TableFilter<T> {
  label: string;
  options: SelectOption[];
  matches: (row: T, value: string) => boolean;
}

export interface DataTableProps<T> {
  caption: string;
  rows: T[];
  columns: TableColumn<T>[];
  rowKey: (row: T) => string;
  searchText?: (row: T) => string;
  filters?: TableFilter<T>[];
  initialSort?: { key: string; direction: Direction };
}

function compare(a: SortValue, b: SortValue, direction: Direction): number {
  if (a === null || b === null) return a === b ? 0 : a === null ? 1 : -1;
  const order =
    typeof a === "number" && typeof b === "number"
      ? a - b
      : String(a).localeCompare(String(b), "tr", { numeric: true });
  return direction === "asc" ? order : -order;
}

/** Main link of a row; on small screens it covers the whole card. */
export function RowLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="font-semibold break-words text-ink after:absolute after:inset-0 after:content-[''] hover:text-brand-300 md:underline-offset-4 md:after:content-none md:hover:underline"
    >
      {children}
    </Link>
  );
}

/**
 * Sortable, filterable table. Below ``md`` each row is laid out as a card, so the table never
 * scrolls sideways; explicit roles keep the table semantics when ``display`` changes.
 */
export function DataTable<T>({
  caption,
  rows,
  columns,
  rowKey,
  searchText,
  filters = [],
  initialSort,
}: DataTableProps<T>) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Record<string, string>>({});
  const [sort, setSort] = useState(initialSort ?? null);

  // A single row needs no search, filter or sorting.
  const controls = rows.length > 1;
  const needle = controls ? query.trim().toLocaleLowerCase("tr") : "";
  const matching = rows.filter(
    (row) =>
      (!needle || !searchText || searchText(row).toLocaleLowerCase("tr").includes(needle)) &&
      (!controls ||
        filters.every((filter) => {
          const value = selected[filter.label];
          return !value || filter.matches(row, value);
        })),
  );
  const sortValue = columns.find((column) => column.key === sort?.key)?.sortValue;
  const visible =
    sort && sortValue
      ? [...matching].sort((a, b) => compare(sortValue(a), sortValue(b), sort.direction))
      : matching;
  const sortable = columns.filter((column) => column.sortValue);

  function toggleSort(key: string) {
    setSort((current) => ({
      key,
      direction: current?.key === key && current.direction === "asc" ? "desc" : "asc",
    }));
  }

  return (
    <div className="flex min-w-0 flex-col gap-space-md">
      {controls && (searchText || filters.length > 0 || sortable.length > 0) && (
        <div
          className={cn(
            "grid gap-space-sm sm:grid-cols-2 md:flex md:items-end",
            !searchText && filters.length === 0 && "md:hidden",
          )}
        >
          {searchText && (
            <div className="md:w-72">
              <Input
                label="Listede ara"
                type="search"
                autoComplete="off"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </div>
          )}
          {filters.map((filter) => (
            <div key={filter.label} className="md:w-52">
              <Select
                label={filter.label}
                placeholder="Tümü"
                options={filter.options}
                value={selected[filter.label] ?? ""}
                onChange={(event) =>
                  setSelected((current) => ({ ...current, [filter.label]: event.target.value }))
                }
              />
            </div>
          ))}
          {sortable.length > 0 && (
            <div className="md:hidden">
              <Select
                label="Sırala"
                placeholder="Varsayılan"
                options={sortable.flatMap((column) => [
                  { value: `${column.key}:asc`, label: `${column.header} (artan)` },
                  { value: `${column.key}:desc`, label: `${column.header} (azalan)` },
                ])}
                value={sort ? `${sort.key}:${sort.direction}` : ""}
                onChange={(event) => {
                  const [key, direction] = event.target.value.split(":");
                  setSort(key ? { key, direction: direction === "desc" ? "desc" : "asc" } : null);
                }}
              />
            </div>
          )}
          <p role="status" className="text-caption text-ink-muted md:ml-auto md:pb-space-sm">
            {visible.length} / {rows.length} kayıt
          </p>
        </div>
      )}

      {visible.length === 0 ? (
        <p className="rounded-control border border-dashed border-surface-border p-space-lg text-center text-ink-muted">
          Ölçütlere uyan kayıt yok. Aramayı veya filtreyi değiştirin.
        </p>
      ) : (
        <table role="table" className="block w-full text-left md:table">
          <caption className="sr-only">{caption}</caption>
          <thead role="rowgroup" className="hidden md:table-header-group">
            <tr role="row" className="border-b border-surface-border">
              {columns.map((column) => {
                const active = sort?.key === column.key ? sort.direction : null;
                return (
                  <th
                    key={column.key}
                    role="columnheader"
                    scope="col"
                    aria-sort={active ? (active === "asc" ? "ascending" : "descending") : undefined}
                    className={cn(
                      "px-space-sm py-space-xs text-caption font-semibold whitespace-nowrap text-ink-muted",
                      column.align === "right" && "text-right",
                    )}
                  >
                    {controls && column.sortValue ? (
                      <button
                        type="button"
                        onClick={() => toggleSort(column.key)}
                        className={cn(
                          "inline-flex min-h-8 items-center gap-space-2xs rounded-control hover:text-ink",
                          active && "text-ink",
                        )}
                      >
                        {column.header}
                        <span aria-hidden="true" className={active ? undefined : "opacity-50"}>
                          {active === "asc" ? "↑" : active === "desc" ? "↓" : "↕"}
                        </span>
                      </button>
                    ) : (
                      column.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody role="rowgroup" className="flex flex-col gap-space-sm md:table-row-group">
            {visible.map((row) => (
              <tr
                key={rowKey(row)}
                role="row"
                className="relative flex flex-col gap-space-xs rounded-control border border-surface-border bg-surface-muted p-space-md transition-colors hover:bg-surface-raised md:table-row md:rounded-none md:border-0 md:border-b md:bg-transparent md:p-0 md:last:border-b-0"
              >
                {columns.map((column) => (
                  <td
                    key={column.key}
                    role="cell"
                    data-label={column.header}
                    className={cn(
                      "min-w-0 md:table-cell md:px-space-sm md:py-space-sm md:align-middle",
                      column.primary
                        ? "block"
                        : "flex items-center justify-between gap-space-md text-right before:shrink-0 before:text-caption before:text-ink-muted before:content-[attr(data-label)] md:before:content-none",
                      !column.primary && column.align !== "right" && "md:text-left",
                      column.align === "right" && "md:text-right",
                    )}
                  >
                    {column.cell(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
