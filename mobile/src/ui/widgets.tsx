/** Small building blocks of the screens. */

import type { ComponentChildren } from "preact";
import { useEffect, useState } from "preact/hooks";
import { T } from "./texts";

const ICONS = {
  back: "M15 5l-7 7 7 7",
  check: "M5 12.5l4.5 4.5L19 7.5",
  close: "M6 6l12 12M18 6L6 18",
  more: "M12 5.5v.01M12 12v.01M12 18.5v.01",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  cards: "M4 5h10v14H4zM17 7l3 1-3 11",
  crop: "M7 3v14h14M3 7h14v14",
  sheet: "M6 3h12v18H6zM6 10h12M12 10v11",
  right: "M19 12a7 7 0 1 1-2.5-5.4M19 3v5h-5",
  left: "M5 12a7 7 0 1 0 2.5-5.4M5 3v5h5",
  trash: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13",
  label: "M4 4h8l8 8-8 8-8-8zM8.5 8.5v.01",
};

export const Icon = ({ name }: { name: keyof typeof ICONS }) => (
  <svg viewBox="0 0 24 24" class="icon" aria-hidden="true">
    <path d={ICONS[name]} />
  </svg>
);

export function IconButton(props: {
  icon: keyof typeof ICONS;
  label: string;
  onClick: () => void;
  disabled?: boolean;
}) {
  const { icon, label, onClick, disabled } = props;
  return (
    <button type="button" class="icon-button" aria-label={label} onClick={onClick} disabled={disabled}>
      <Icon name={icon} />
    </button>
  );
}

/** One choice out of a few, shown as buttons side by side. */
export function Choice<V extends string>(props: {
  options: [V, string][];
  value: V | undefined;
  onChange: (value: V) => void;
}) {
  return (
    <div class="choice">
      {props.options.map(([value, text]) => (
        <button
          type="button"
          key={value}
          aria-pressed={value === props.value}
          onClick={() => props.onChange(value)}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

export function Slider(props: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  format: (value: number) => string;
  onChange: (value: number) => void;
}) {
  const { label, value, min, max, step, format, onChange } = props;
  const change = (next: number) => {
    const rounded = Math.round(next / step) * step;
    onChange(Number(Math.min(max, Math.max(min, rounded)).toFixed(3)));
  };
  return (
    <div class="slider">
      <div class="row">
        <span>{label}</span>
        <strong>{format(value)}</strong>
      </div>
      <div class="row">
        <IconButton icon="minus" label={`${label}: ${T.fewer}`} onClick={() => change(value - step)} />
        <input
          type="range"
          aria-label={label}
          {...{ min, max, step, value }}
          onInput={(event) => change(Number(event.currentTarget.value))}
        />
        <IconButton icon="plus" label={`${label}: ${T.another}`} onClick={() => change(value + step)} />
      </div>
    </div>
  );
}

export const Switch = (props: {
  label: string;
  checked: boolean;
  onChange: (value: boolean) => void;
}) => (
  <label class="switch">
    <span>{props.label}</span>
    <input
      type="checkbox"
      checked={props.checked}
      onChange={(event) => props.onChange(event.currentTarget.checked)}
    />
  </label>
);

/** Two lengths in cm. Reports only complete input. */
export function SizeInput(props: {
  width: string;
  height: string;
  onApply: (width: string, height: string) => void;
}) {
  const [width, setWidth] = useState(props.width);
  const [height, setHeight] = useState(props.height);
  useEffect(() => {
    setWidth(props.width);
    setHeight(props.height);
  }, [props.width, props.height]);
  return (
    <form
      class="row size"
      onSubmit={(event) => {
        event.preventDefault();
        (document.activeElement as HTMLElement | null)?.blur();
        props.onApply(width, height);
      }}
    >
      <input
        inputMode="decimal"
        aria-label={T.width}
        value={width}
        onInput={(event) => setWidth(event.currentTarget.value)}
      />
      <span>×</span>
      <input
        inputMode="decimal"
        aria-label={T.height}
        value={height}
        onInput={(event) => setHeight(event.currentTarget.value)}
      />
      <span>cm</span>
      <button type="submit" class="button">
        {T.apply}
      </button>
    </form>
  );
}

/** A panel that slides in from the bottom. */
export const BottomSheet = (props: {
  title: string;
  onClose: () => void;
  children: ComponentChildren;
}) => (
  <div class="overlay" onClick={(event) => event.target === event.currentTarget && props.onClose()}>
    <section class="bottom-sheet" role="dialog" aria-label={props.title}>
      <header class="row">
        <h2>{props.title}</h2>
        <IconButton icon="close" label={T.close} onClick={props.onClose} />
      </header>
      {props.children}
    </section>
  </div>
);

export const Empty = (props: { title: string; text: string; children?: ComponentChildren }) => (
  <div class="empty">
    <h2>{props.title}</h2>
    <p>{props.text}</p>
    {props.children}
  </div>
);
