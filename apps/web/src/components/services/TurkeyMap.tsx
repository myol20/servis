"use client";

import { useEffect, useRef, useState, type PointerEvent } from "react";
import { Button, cn, Icon } from "@/components/ui";
import {
  clampView,
  fitView,
  framePosition,
  groupPins,
  homeView,
  MAX_SCALE,
  type MapView,
  type Point,
} from "@/lib/mapView";
import type { MapBranch } from "@/lib/services";
import { mapGeometry, provinces } from "@/lib/turkiyeMap";

export interface Station {
  branch: MapBranch;
  point: Point;
}

interface Props {
  stations: Station[];
  /** Cities that have a listed branch, whatever the current filter is. */
  servedCities: ReadonlySet<string>;
  activeCity: string;
  selectedId: string | null;
  view: MapView;
  onViewChange: (view: MapView) => void;
  onSelect: (id: string) => void;
  onCity: (city: string) => void;
}

const { width, height } = mapGeometry;
const DRAG_THRESHOLD = 5;

function PinShape({ sponsored, selected }: { sponsored: boolean; selected: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "flex items-center justify-center border-2 shadow-lg",
        selected ? "size-9" : "size-7",
        sponsored ? "rotate-45 rounded-md" : "rounded-full",
        selected
          ? "border-brand-400 bg-white text-surface-base ring-4 ring-brand-400/40"
          : sponsored
            ? "border-surface-base bg-warning text-surface-base"
            : "border-surface-base bg-brand-500 text-white",
      )}
    >
      <Icon
        name={sponsored ? "star" : "wrench"}
        className={cn(selected ? "size-5" : "size-4", sponsored && "-rotate-45")}
      />
    </span>
  );
}

function Legend() {
  return (
    <ul className="flex flex-wrap items-center gap-x-space-md gap-y-space-xs text-caption text-ink-muted">
      <li className="flex items-center gap-space-xs">
        <PinShape sponsored={false} selected={false} /> Doğrulanmış
      </li>
      <li className="flex items-center gap-space-xs">
        <PinShape sponsored selected={false} /> Sponsorlu
      </li>
      <li className="flex items-center gap-space-xs">
        <span
          aria-hidden="true"
          className="size-5 rounded-full border-2 border-brand-400 bg-white ring-2 ring-brand-400/40"
        />
        Seçili
      </li>
      <li className="flex items-center gap-space-xs">
        <span
          aria-hidden="true"
          className="flex size-7 items-center justify-center rounded-full border-2 border-brand-400 bg-surface-base font-semibold text-ink"
        >
          3
        </span>
        Yakın istasyonlar
      </li>
    </ul>
  );
}

/** Province map drawn from bundled outlines; no map provider and no user location (ADR-005). */
export function TurkeyMap({
  stations,
  servedCities,
  activeCity,
  selectedId,
  view,
  onViewChange,
  onSelect,
  onCity,
}: Props) {
  const frameRef = useRef<HTMLDivElement>(null);
  const drag = useRef<{ id: number; x: number; y: number; view: MapView; moved: boolean } | null>(
    null,
  );
  const [dragging, setDragging] = useState(false);
  const [frameWidth, setFrameWidth] = useState(800);

  useEffect(() => {
    const frame = frameRef.current;
    if (!frame || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry && entry.contentRect.width > 0) setFrameWidth(entry.contentRect.width);
    });
    observer.observe(frame);
    return () => observer.disconnect();
  }, []);

  function startDrag(event: PointerEvent<HTMLDivElement>) {
    if (view.scale === 1 || event.button !== 0) return;
    drag.current = {
      id: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      view,
      moved: false,
    };
  }

  function moveDrag(event: PointerEvent<HTMLDivElement>) {
    const start = drag.current;
    if (!start || start.id !== event.pointerId) return;
    const dx = event.clientX - start.x;
    const dy = event.clientY - start.y;
    if (!start.moved) {
      if (Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
      start.moved = true;
      // Capturing also keeps the release from counting as a click on a pin or province.
      event.currentTarget.setPointerCapture?.(event.pointerId);
      setDragging(true);
    }
    const unit = width / frameWidth / start.view.scale;
    onViewChange(
      clampView({
        scale: start.view.scale,
        x: start.view.x - dx * unit,
        y: start.view.y - dy * unit,
      }),
    );
  }

  function endDrag() {
    drag.current = null;
    setDragging(false);
  }

  const zoom = (factor: number) => onViewChange(clampView({ ...view, scale: view.scale * factor }));
  const motion = dragging ? "" : "transition-all duration-300 motion-reduce:transition-none";

  const selected = stations.find(({ branch }) => branch.id === selectedId);
  const groups = groupPins(
    stations.filter((station) => station !== selected),
    view.scale,
    frameWidth,
  );
  const inFrame = (point: Point) => {
    const { x, y } = framePosition(view, point);
    return x >= 0 && x <= 100 && y >= 0 && y <= 100;
  };
  const place = (point: Point) => {
    const { x, y } = framePosition(view, point);
    return { left: `${x}%`, top: `${y}%` };
  };
  const pin = cn("absolute -translate-x-1/2 -translate-y-1/2 rounded-full p-0.5", motion);
  const pinLabel = ({ branch }: Station) =>
    [branch.name, `${branch.district}, ${branch.city}`, "doğrulanmış", branch.sponsored_label]
      .filter(Boolean)
      .join(", ");

  return (
    <div className="flex min-w-0 flex-col gap-space-sm">
      <div
        ref={frameRef}
        role="group"
        aria-label="Türkiye servis haritası"
        onPointerDown={startDrag}
        onPointerMove={moveDrag}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
        style={{ aspectRatio: `${width} / ${height}` }}
        className={cn(
          "relative w-full overflow-hidden border-y border-surface-border bg-surface-base select-none sm:rounded-card sm:border-x",
          view.scale > 1 && "touch-none",
          view.scale > 1 && (dragging ? "cursor-grabbing" : "cursor-grab"),
        )}
      >
        <svg
          aria-hidden="true"
          viewBox={`0 0 ${width} ${height}`}
          className="absolute inset-0 size-full"
        >
          <g
            className={motion}
            style={{
              transform: `translate(${width / 2 - view.x * view.scale}px, ${height / 2 - view.y * view.scale}px) scale(${view.scale})`,
            }}
          >
            {provinces.map((province) => {
              const served = servedCities.has(province.name);
              return (
                <path
                  key={province.code}
                  d={province.d}
                  data-il={province.name}
                  vectorEffect="non-scaling-stroke"
                  strokeWidth="1"
                  onClick={served ? () => onCity(province.name) : undefined}
                  className={cn(
                    "stroke-surface-control/60 transition-colors",
                    province.name === activeCity
                      ? "fill-brand-800"
                      : served
                        ? "cursor-pointer fill-surface-raised hover:fill-brand-900"
                        : "fill-surface-muted",
                  )}
                />
              );
            })}
          </g>
        </svg>
        {groups.filter(inFrame).map((group) => {
          const [first] = group.items;
          if (!first) return null;
          if (group.items.length === 1) {
            return (
              <button
                key={first.branch.id}
                type="button"
                aria-pressed={false}
                aria-label={pinLabel(first)}
                title={first.branch.name}
                onClick={() => onSelect(first.branch.id)}
                style={place(group)}
                className={cn(pin, "hover:z-10 focus-visible:z-10")}
              >
                <PinShape sponsored={first.branch.sponsored_label !== null} selected={false} />
              </button>
            );
          }
          return (
            <button
              key={`grup-${first.branch.id}`}
              type="button"
              aria-label={`${group.items.length} yakın istasyon, yakınlaştır`}
              onClick={() => {
                // Branches at one address cannot be separated by zooming in.
                if (view.scale >= MAX_SCALE) onSelect(first.branch.id);
                else onViewChange(fitView(group.items.map((item) => item.point)));
              }}
              style={place(group)}
              className={pin}
            >
              <span className="flex size-8 items-center justify-center rounded-full border-2 border-brand-400 bg-surface-base font-semibold text-ink tabular-nums shadow-lg">
                {group.items.length}
              </span>
            </button>
          );
        })}
        {selected && inFrame(selected.point) && (
          <button
            type="button"
            aria-pressed
            aria-label={pinLabel(selected)}
            onClick={() => onSelect(selected.branch.id)}
            style={place(selected.point)}
            className={cn(pin, "z-20")}
          >
            <PinShape sponsored={selected.branch.sponsored_label !== null} selected />
          </button>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-space-sm px-space-md sm:px-0">
        <Legend />
        <div role="group" aria-label="Harita yakınlığı" className="flex flex-wrap gap-space-xs">
          <Button
            variant="secondary"
            aria-label="Yakınlaştır"
            disabled={view.scale >= MAX_SCALE}
            onClick={() => zoom(2)}
          >
            +
          </Button>
          <Button
            variant="secondary"
            aria-label="Uzaklaştır"
            disabled={view.scale <= 1}
            onClick={() => zoom(0.5)}
          >
            −
          </Button>
          <Button
            variant="secondary"
            disabled={view.scale <= 1}
            onClick={() => onViewChange(homeView)}
          >
            Tüm Türkiye
          </Button>
        </div>
      </div>
    </div>
  );
}
