/** The scan with its frames. Works with one finger, two fingers or a mouse. */

import { useEffect, useRef } from "preact/hooks";
import { contains, corners, resizeFromCorner } from "../core/geometry";
import type { Frame, Point, ScanPage } from "../core/models";

const HANDLE_REACH = 30;
const HANDLE_SIZE = 9;
const LOUPE_RADIUS = 58;
const LOUPE_ZOOM = 2.5;
const MAX_ZOOM = 12;

interface View {
  scale: number; // screen pixels per page pixel
  x: number; // position of the page on the screen
  y: number;
}

type Gesture =
  | { kind: "corner"; corner: number; frame: Frame; offset: Point }
  | { kind: "move"; frame: Frame; start: Point }
  | { kind: "pan"; view: View; start: Point }
  | { kind: "pinch"; view: View; middle: Point; distance: number };

export function FrameEditor(props: {
  bitmap: ImageBitmap;
  page: ScanPage;
  frames: Frame[];
  selectedId: string | undefined;
  onSelect: (id: string) => void;
  onChange: (frame: Frame) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const view = useRef<View>({ scale: 0, x: 0, y: 0 });
  const pointers = useRef(new Map<number, Point>());
  const gesture = useRef<Gesture | undefined>(undefined);
  const latest = useRef(props);
  latest.current = props;

  const paint = () => {
    if (!canvas.current) return;
    const { bitmap, page, frames, selectedId } = latest.current;
    const active = gesture.current;
    const selected = frames.find((frame) => frame.id === selectedId);
    draw(canvas.current, view.current, bitmap, page, frames, selected,
      active?.kind === "corner" ? active.corner : undefined);
  };
  useEffect(paint);

  useEffect(() => {
    const observer = new ResizeObserver(() => {
      if (!canvas.current) return;
      fit(view.current, canvas.current, props.page);
      paint();
    });
    observer.observe(canvas.current!);
    return () => observer.disconnect();
  }, []);

  const position = (event: PointerEvent): Point => {
    const box = canvas.current!.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  };
  const toPage = ([x, y]: Point): Point => {
    const { scale, x: left, y: top } = view.current;
    return [(x - left) / scale, (y - top) / scale];
  };

  const down = (event: PointerEvent) => {
    canvas.current!.setPointerCapture(event.pointerId);
    pointers.current.set(event.pointerId, position(event));
    const points = [...pointers.current.values()];
    if (points.length === 2) {
      // The first finger may have moved a frame a little: put it back.
      const active = gesture.current;
      if (active && "frame" in active) latest.current.onChange(active.frame);
      gesture.current = { kind: "pinch", view: { ...view.current }, ...pinch(points) };
      return;
    }
    if (points.length > 2) return;
    const { frames, selectedId, onSelect } = latest.current;
    const at = toPage(points[0]);
    const selected = frames.find((frame) => frame.id === selectedId);
    if (selected) {
      const distances = corners(selected).map(
        ([x, y]) => Math.hypot(x - at[0], y - at[1]) * view.current.scale,
      );
      const nearest = distances.indexOf(Math.min(...distances));
      if (distances[nearest] < HANDLE_REACH) {
        const [x, y] = corners(selected)[nearest];
        const offset: Point = [x - at[0], y - at[1]];
        gesture.current = { kind: "corner", corner: nearest, frame: selected, offset };
        return paint();
      }
    }
    const inside = (frame: Frame) => contains(frame, at);
    const hit = selected && inside(selected) ? selected : frames.find(inside);
    if (hit) {
      if (hit !== selected) onSelect(hit.id);
      gesture.current = { kind: "move", frame: hit, start: at };
    } else gesture.current = { kind: "pan", view: { ...view.current }, start: points[0] };
  };

  const move = (event: PointerEvent) => {
    if (!pointers.current.has(event.pointerId)) return;
    const point = position(event);
    pointers.current.set(event.pointerId, point);
    const active = gesture.current;
    if (!active) return;
    const { onChange, page } = latest.current;
    if (active.kind === "corner") {
      const [x, y] = toPage(point);
      onChange(resizeFromCorner(active.frame, active.corner, [x + active.offset[0], y + active.offset[1]]));
    } else if (active.kind === "move") {
      const [x, y] = toPage(point);
      const { center_px: [cx, cy] } = active.frame;
      const [dx, dy] = [x - active.start[0], y - active.start[1]];
      // Ignore the tremble of a tap.
      if (Math.hypot(dx, dy) * view.current.scale < 4) return;
      const inside = (value: number, limit: number) => Math.min(Math.max(value, 0), limit);
      onChange({
        ...active.frame,
        center_px: [inside(cx + dx, page.width_px), inside(cy + dy, page.height_px)],
      });
    } else {
      if (active.kind === "pan") {
        view.current.x = active.view.x + point[0] - active.start[0];
        view.current.y = active.view.y + point[1] - active.start[1];
      } else {
        const now = pinch([...pointers.current.values()]);
        const smallest = fitScale(canvas.current!, page);
        const wanted = (active.view.scale * now.distance) / active.distance;
        const scale = Math.min(Math.max(wanted, smallest), smallest * MAX_ZOOM);
        const factor = scale / active.view.scale;
        view.current = {
          scale,
          x: now.middle[0] - (active.middle[0] - active.view.x) * factor,
          y: now.middle[1] - (active.middle[1] - active.view.y) * factor,
        };
      }
      keepInside(view.current, canvas.current!, page);
      paint();
    }
  };

  const up = (event: PointerEvent) => {
    pointers.current.delete(event.pointerId);
    const [rest] = pointers.current.values();
    gesture.current = rest && { kind: "pan", view: { ...view.current }, start: rest };
    paint();
  };

  return (
    <canvas
      ref={canvas}
      class="canvas"
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={up}
    />
  );
}

function pinch([a, b]: Point[]): { middle: Point; distance: number } {
  return {
    middle: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2],
    distance: Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1])),
  };
}

const fitScale = (canvas: HTMLCanvasElement, page: ScanPage) =>
  Math.min((canvas.clientWidth - 16) / page.width_px, (canvas.clientHeight - 16) / page.height_px);

function fit(view: View, canvas: HTMLCanvasElement, page: ScanPage): void {
  view.scale = fitScale(canvas, page);
  keepInside(view, canvas, page);
}

/** Center a page that is smaller than the screen, and never lose a larger one. */
function keepInside(view: View, canvas: HTMLCanvasElement, page: ScanPage): void {
  const limit = (at: number, size: number, room: number) =>
    size <= room - 16 ? (room - size) / 2 : Math.min(8, Math.max(room - size - 8, at));
  view.x = limit(view.x, page.width_px * view.scale, canvas.clientWidth);
  view.y = limit(view.y, page.height_px * view.scale, canvas.clientHeight);
}

function outline(context: CanvasRenderingContext2D, points: Point[]): void {
  context.beginPath();
  for (const [x, y] of points) context.lineTo(x, y);
  context.closePath();
}

function draw(
  canvas: HTMLCanvasElement,
  view: View,
  bitmap: ImageBitmap,
  page: ScanPage,
  frames: Frame[],
  selected: Frame | undefined,
  dragged: number | undefined,
): void {
  if (!view.scale) fit(view, canvas, page);
  const ratio = window.devicePixelRatio || 1;
  const [width, height] = [canvas.clientWidth, canvas.clientHeight];
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  const context = canvas.getContext("2d")!;
  context.setTransform(ratio, 0, 0, ratio, 0, 0);
  const style = getComputedStyle(canvas);
  const accent = style.getPropertyValue("--selection");
  const dim = style.getPropertyValue("--scan-dim");
  const toScreen = ([x, y]: Point): Point => [x * view.scale + view.x, y * view.scale + view.y];
  const [w, h] = [page.width_px * view.scale, page.height_px * view.scale];
  context.imageSmoothingQuality = "high";
  context.drawImage(bitmap, view.x, view.y, w, h);

  if (selected) {
    outline(context, corners(selected).map(toScreen));
    context.rect(view.x, view.y, w, h);
    context.fillStyle = dim;
    context.fill("evenodd");
  }
  frames.forEach((frame, index) => {
    const points = corners(frame).map(toScreen);
    const chosen = frame === selected;
    outline(context, points);
    context.strokeStyle = accent;
    context.lineWidth = chosen ? 2.5 : 2;
    context.setLineDash(chosen ? [] : [7, 5]);
    context.stroke();
    context.setLineDash([]);
    if (chosen) {
      for (const [x, y] of points) {
        context.beginPath();
        context.arc(x, y, HANDLE_SIZE, 0, 2 * Math.PI);
        context.fillStyle = "#fff";
        context.fill();
        context.stroke();
      }
    }
    const [x, y] = toScreen(frame.center_px);
    context.beginPath();
    context.arc(x, y, 14, 0, 2 * Math.PI);
    context.fillStyle = accent;
    context.fill();
    context.fillStyle = "#fff";
    context.font = "700 14px Figtree, sans-serif";
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.fillText(`${index + 1}${frame.certain ? "" : "?"}`, x, y + 1);
  });

  if (selected && dragged !== undefined) {
    // The finger covers the corner: show it enlarged in the opposite corner of the screen.
    const corner = toScreen(corners(selected)[dragged]);
    const edge = LOUPE_RADIUS + 10;
    const at: Point = [corner[0] < width / 2 ? width - edge : edge, corner[1] < height / 2 ? height - edge : edge];
    context.save();
    context.beginPath();
    context.arc(...at, LOUPE_RADIUS, 0, 2 * Math.PI);
    context.fillStyle = "#fff";
    context.fill();
    context.clip();
    context.translate(...at);
    context.scale(LOUPE_ZOOM, LOUPE_ZOOM);
    context.translate(-corner[0], -corner[1]);
    context.drawImage(bitmap, view.x, view.y, w, h);
    outline(context, corners(selected).map(toScreen));
    context.lineWidth = 1.5 / LOUPE_ZOOM;
    context.stroke();
    context.restore();
    context.beginPath();
    context.arc(...at, LOUPE_RADIUS, 0, 2 * Math.PI);
    context.lineWidth = 3;
    context.stroke();
  }
}

/** Draw the finished card in screen resolution. */
export function drawPreview(
  canvas: HTMLCanvasElement,
  bitmap: ImageBitmap,
  page: ScanPage,
  frame: Frame,
): void {
  const [frameW, frameH] = frame.size_px;
  const factor = 700 / Math.max(frameW, frameH);
  const sideways = frame.quarter_turns % 2 !== 0;
  canvas.width = Math.round((sideways ? frameH : frameW) * factor);
  canvas.height = Math.round((sideways ? frameW : frameH) * factor);
  const context = canvas.getContext("2d")!;
  context.fillStyle = "#fff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.translate(canvas.width / 2, canvas.height / 2);
  context.rotate(((frame.quarter_turns * 90 - frame.angle_deg) * Math.PI) / 180);
  context.scale(factor, factor);
  context.imageSmoothingQuality = "high";
  context.drawImage(bitmap, -frame.center_px[0], -frame.center_px[1], page.width_px, page.height_px);
}
