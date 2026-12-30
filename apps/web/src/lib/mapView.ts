import type { Coordinates } from "./services";
import { mapGeometry } from "./turkiyeMap";

export interface Point {
  x: number;
  y: number;
}

/** Visible part of the map: magnification and centre in map units. */
export interface MapView extends Point {
  scale: number;
}

export interface PinGroup<T> extends Point {
  items: T[];
}

const { width, height, padding, west, north, lonScale, unitsPerDegree } = mapGeometry;

export const MAX_SCALE = 64;
export const homeView: MapView = { scale: 1, x: width / 2, y: height / 2 };

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

export function project({ lat, lon }: Coordinates): Point {
  return {
    x: (lon - west) * lonScale * unitsPerDegree + padding,
    y: (north - lat) * unitsPerDegree + padding,
  };
}

/** Keeps the magnification in range and the map edges outside the frame. */
export function clampView(view: MapView): MapView {
  const scale = clamp(view.scale, 1, MAX_SCALE);
  const halfWidth = width / scale / 2;
  const halfHeight = height / scale / 2;
  return {
    scale,
    x: clamp(view.x, halfWidth, width - halfWidth),
    y: clamp(view.y, halfHeight, height - halfHeight),
  };
}

/** Position inside the frame in percent. */
export function framePosition(view: MapView, point: Point): Point {
  return {
    x: 50 + ((point.x - view.x) * view.scale * 100) / width,
    y: 50 + ((point.y - view.y) * view.scale * 100) / height,
  };
}

export function fitView(points: Point[], maxScale = MAX_SCALE): MapView {
  if (points.length === 0) return homeView;
  const xs = points.map((point) => point.x);
  const ys = points.map((point) => point.y);
  const [left, right] = [Math.min(...xs), Math.max(...xs)];
  const [top, bottom] = [Math.min(...ys), Math.max(...ys)];
  const scale = Math.min(
    maxScale,
    (0.7 * width) / Math.max(right - left, 1),
    (0.7 * height) / Math.max(bottom - top, 1),
  );
  return clampView({ scale, x: (left + right) / 2, y: (top + bottom) / 2 });
}

/** Centres one point, close enough to tell it apart from its nearest neighbour. */
export function focusView(point: Point, others: Point[]): MapView {
  const distances = others
    .map((other) => Math.hypot(other.x - point.x, other.y - point.y))
    .filter((distance) => distance > 0);
  const nearest = Math.min(width, ...distances);
  return clampView({ ...point, scale: Math.max(4, (0.1 * width) / nearest) });
}

/** Merges points that would overlap when drawn less than `minPixels` apart. */
export function groupPins<T extends { point: Point }>(
  items: T[],
  scale: number,
  frameWidth: number,
  minPixels = 34,
): PinGroup<T>[] {
  const minDistance = (minPixels * width) / frameWidth / scale;
  const groups: PinGroup<T>[] = [];
  for (const item of items) {
    const near = groups.find(
      (group) => Math.hypot(group.x - item.point.x, group.y - item.point.y) < minDistance,
    );
    if (!near) {
      groups.push({ ...item.point, items: [item] });
      continue;
    }
    near.items.push(item);
    near.x = near.items.reduce((sum, { point }) => sum + point.x, 0) / near.items.length;
    near.y = near.items.reduce((sum, { point }) => sum + point.y, 0) / near.items.length;
  }
  return groups;
}
