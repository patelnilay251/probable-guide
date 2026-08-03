/* PRDX UI — component kit
   React + Tailwind. Colors, radii and type read from prdx-tokens.css via CSS
   variables, so this file drops into any Tailwind project without touching the
   config.

   Sections:
     1. Primitives      — verified against the Figma source
     2. Derived         — extrapolated from the primitives, not in the source
     3. Layout          — canvas, columns, grid overlay
*/

import React from 'react';

const cx = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(' ');

/* Shared type roles. Labels are uppercase micro; values are white and sit at
   the end of the same row. This pairing is the signature of the system. */
const LABEL = "text-[10px] font-medium uppercase tracking-wide text-[var(--prdx-text-3)]";
const VALUE = "text-[10px] font-medium text-[var(--prdx-text)]";
const TITLE = "text-[11px] font-medium uppercase text-[var(--prdx-text-3)]";

/* ------------------------------------------------------------------ */
/* 1. PRIMITIVES                                                       */
/* ------------------------------------------------------------------ */

/** Container for every group of controls. Panels stack in a column with 24px
 *  between them; nothing floats loose on the canvas. */
export function Panel({
  title,
  meta,
  lift = false,
  className,
  children,
}: {
  title?: string;
  meta?: React.ReactNode;
  lift?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section
      className={cx(
        'flex flex-col gap-3.5 rounded-[var(--prdx-r-lg)] border border-[var(--prdx-border)] bg-[var(--prdx-surface)] p-4',
        className
      )}
      style={lift ? { boxShadow: 'var(--prdx-lift)' } : undefined}
    >
      {(title || meta) && (
        <header className="flex items-center justify-between">
          {title && <h2 className={TITLE}>{title}</h2>}
          {meta && <span className="text-[10px] font-medium text-[var(--prdx-text-2)]">{meta}</span>}
        </header>
      )}
      {children}
    </section>
  );
}

/** Single-character shortcut hint. Sits at the end of a Row. */
export function Keycap({ children, onAccent = false }: { children: React.ReactNode; onAccent?: boolean }) {
  return (
    <span
      className={cx(
        'flex size-4 items-center justify-center rounded-[var(--prdx-r-sm)] border text-[9px] font-medium',
        onAccent
          ? 'border-black/20 text-black'
          : 'border-[var(--prdx-border)] text-[var(--prdx-text-4)]'
      )}
    >
      {children}
    </span>
  );
}

/** The workhorse list item: a tool, a nav target, a menu entry. Active state is
 *  a full accent fill with dark ink — loud on purpose, so only one per group. */
export function Row({
  label,
  hint,
  active = false,
  onClick,
}: {
  label: string;
  hint?: string;
  active?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cx(
        'flex w-full items-center justify-between px-3 py-2 text-left transition-colors',
        active
          ? 'rounded-[var(--prdx-r-md)] bg-[var(--prdx-accent)]'
          : 'rounded-[var(--prdx-r-md)] border border-[var(--prdx-border)] bg-transparent hover:bg-[var(--prdx-sunken)]'
      )}
    >
      <span
        className={cx(
          'text-[11px] font-medium uppercase',
          active ? 'text-black' : 'text-[var(--prdx-text-3)]'
        )}
      >
        {label}
      </span>
      {hint && <Keycap onAccent={active}>{hint}</Keycap>}
    </button>
  );
}

/** Color entry: dot, hex, slot number, remove affordance. Selection is marked
 *  with a lifted surface and a brighter border rather than the accent, because
 *  the swatch itself already carries color. */
export function SwatchRow({
  hex,
  slot,
  selected = false,
  onSelect,
  onRemove,
}: {
  hex: string;
  slot: string;
  selected?: boolean;
  onSelect?: () => void;
  onRemove?: () => void;
}) {
  return (
    <div
      onClick={onSelect}
      className={cx(
        'flex cursor-pointer items-center justify-between rounded-[10px] border py-2 pl-2.5 pr-3',
        selected
          ? 'border-[var(--prdx-border-strong)] bg-[var(--prdx-raised)]'
          : 'border-[var(--prdx-border)] bg-[var(--prdx-sunken)]'
      )}
    >
      <div className="flex items-center gap-2.5">
        <span className="size-5 rounded-full border border-white/10" style={{ background: hex }} />
        <span className="text-[12px] font-medium text-[var(--prdx-text)]">{hex}</span>
      </div>
      <div className="flex items-center gap-3">
        <span className="text-[10px] font-medium text-[var(--prdx-text-2)]">{slot}</span>
        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            onRemove?.();
          }}
          className="text-[12px] leading-none text-[var(--prdx-text-2)] hover:text-[var(--prdx-text)]"
        >
          ×
        </button>
      </div>
    </div>
  );
}

/** Slider drawn as an array of ticks in a sunken well. There is no track and no
 *  thumb anywhere in this system — the fill is the readout. */
export function TickSlider({
  label,
  value,
  max = 100,
  display,
  ticks = 28,
  onChange,
}: {
  label: string;
  value: number;
  max?: number;
  display?: string;
  ticks?: number;
  onChange?: (v: number) => void;
}) {
  const filled = Math.round((value / max) * ticks);
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-start justify-between">
        <span className={LABEL}>{label}</span>
        <span className={VALUE}>{display ?? value}</span>
      </div>
      <div
        className="flex cursor-pointer items-center gap-[3px] rounded-[var(--prdx-r-md)] border border-[var(--prdx-border)] bg-[var(--prdx-sunken)] px-2 py-1.5"
        onClick={(e) => {
          if (!onChange) return;
          const box = e.currentTarget.getBoundingClientRect();
          onChange(Math.round(((e.clientX - box.left) / box.width) * max));
        }}
      >
        {Array.from({ length: ticks }).map((_, i) => (
          <span
            key={i}
            className="h-2 w-px rounded-full"
            style={{ background: i < filled ? 'var(--prdx-fill)' : 'var(--prdx-track)' }}
          />
        ))}
      </div>
    </div>
  );
}

/** Bipolar control with a centered accent needle and rhythmic tick heights —
 *  every fourth tick is taller, which reads as a ruler. Use for adjustments
 *  that run negative to positive: brightness, tone, contrast, balance. */
export function WaveSlider({
  value,
  onReset,
  ticks = 25,
}: {
  value: number;
  onReset?: () => void;
  ticks?: number;
}) {
  return (
    <div className="flex h-16 items-center justify-between rounded-[var(--prdx-r-xl)] bg-[var(--prdx-surface)] px-4">
      <span className="w-6 text-[12px] text-[var(--prdx-accent)]">{value}</span>
      <div className="flex items-center gap-[3px]">
        <span className="h-6 w-px rounded-full bg-[var(--prdx-accent)]" />
        {Array.from({ length: ticks }).map((_, i) => (
          <span
            key={i}
            className={cx('w-px rounded-full bg-[var(--prdx-track)]', i % 3 === 0 ? 'h-3.5' : 'h-2.5')}
          />
        ))}
      </div>
      <button
        type="button"
        onClick={onReset}
        className="flex size-6 items-center justify-center text-[var(--prdx-text)]"
        aria-label="Reset"
      >
        <span className="size-3 border-[1.5px] border-current" />
      </button>
    </div>
  );
}

/** Square tiles for mutually exclusive presets. Selection here is a border
 *  rather than a fill, because these sit in a horizontal strip above content
 *  and an accent fill would out-shout the canvas. */
export function SegmentGroup({
  options,
  value,
  onChange,
}: {
  options: string[];
  value: string;
  onChange?: (v: string) => void;
}) {
  return (
    <div className="flex gap-2">
      {options.map((o) => (
        <button
          key={o}
          type="button"
          onClick={() => onChange?.(o)}
          className={cx(
            'flex size-12 items-center justify-center rounded-[var(--prdx-r-xl)] bg-[var(--prdx-surface)] text-[10px] font-medium text-[var(--prdx-text)]',
            value === o && 'border border-[var(--prdx-border-strong)]'
          )}
        >
          {o}
        </button>
      ))}
    </div>
  );
}

/** Named range with min / current / max printed along the bottom and the fill
 *  shown as a translucent block. Reads like a hardware readout. */
export function RangeReadout({
  label,
  value,
  min = 0,
  max = 100,
}: {
  label: string;
  value: number;
  min?: number;
  max?: number;
}) {
  const pct = ((value - min) / (max - min)) * 100;
  return (
    <div className="relative h-12 w-28 overflow-hidden rounded-[var(--prdx-r-xl)] bg-[var(--prdx-surface)]">
      <div className="absolute inset-y-0 left-0 bg-white/10" style={{ width: `${pct}%` }} />
      <span className="absolute left-2.5 top-2 text-[8px] uppercase tracking-tight text-[var(--prdx-text)]">
        {label}
      </span>
      <div className="absolute inset-x-2.5 bottom-2 flex justify-between text-[8px] uppercase tracking-tight text-[var(--prdx-text)]">
        <span>{min}</span>
        <span>{value}</span>
        <span>{max}</span>
      </div>
    </div>
  );
}

/** Preset pill with an optional gradient sample. Wraps in a flex-wrap set. */
export function Chip({
  label,
  gradient,
  active = false,
  onClick,
}: {
  label: string;
  gradient?: string;
  active?: boolean;
  onClick?: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cx(
        'flex items-center gap-1.5 rounded-[var(--prdx-r-md)] border bg-[var(--prdx-sunken)] px-1.5 py-1',
        active ? 'border-[var(--prdx-border-strong)]' : 'border-[var(--prdx-border)]'
      )}
    >
      {gradient && <span className="h-1.5 w-5 rounded-full" style={{ background: gradient }} />}
      <span className="text-[9px] font-medium uppercase text-[var(--prdx-text-3)]">{label}</span>
    </button>
  );
}

/** Status marker. Accent tone means on, live, or selected. */
export function Badge({ children, tone = 'accent' }: { children: React.ReactNode; tone?: 'accent' | 'muted' }) {
  return (
    <span
      className={cx(
        'rounded-[var(--prdx-r-sm)] px-1.5 py-0.5 text-[9px] font-medium uppercase',
        tone === 'accent'
          ? 'bg-[var(--prdx-accent)] text-[var(--prdx-accent-ink)]'
          : 'border border-[var(--prdx-border)] text-[var(--prdx-text-3)]'
      )}
    >
      {children}
    </span>
  );
}

/** Actions. Primary is an accent pill, secondary is the same pill outlined,
 *  ghost is a low-key bordered block used in pairs inside panels. */
export function Button({
  children,
  variant = 'primary',
  onClick,
  className,
}: {
  children: React.ReactNode;
  variant?: 'primary' | 'secondary' | 'ghost';
  onClick?: () => void;
  className?: string;
}) {
  const styles = {
    primary:
      'h-12 rounded-[var(--prdx-r-pill)] bg-[var(--prdx-accent)] px-6 text-[12px] text-[var(--prdx-accent-ink)]',
    secondary:
      'h-12 rounded-[var(--prdx-r-pill)] border border-[var(--prdx-accent)] px-6 text-[12px] text-[var(--prdx-accent)]',
    ghost:
      'py-2 rounded-[var(--prdx-r-md)] border border-[var(--prdx-border)] text-[10px] uppercase text-[var(--prdx-text-3)] hover:text-[var(--prdx-text)]',
  }[variant];
  return (
    <button type="button" onClick={onClick} className={cx('flex items-center justify-center font-medium', styles, className)}>
      {children}
    </button>
  );
}

/** Horizontal text tabs. No underline, no pill — the active item is simply the
 *  one in accent. Restraint is the point. */
export function TextTabs({
  options,
  value,
  onChange,
}: {
  options: string[];
  value: string;
  onChange?: (v: string) => void;
}) {
  return (
    <div className="flex items-center justify-between px-4">
      {options.map((o) => (
        <button
          key={o}
          type="button"
          onClick={() => onChange?.(o)}
          className={cx(
            'text-[10px] uppercase tracking-tight',
            value === o ? 'text-[var(--prdx-accent)]' : 'text-[var(--prdx-text)]'
          )}
        >
          {o}
        </button>
      ))}
    </div>
  );
}

/** Explanatory copy at the foot of a panel. Lowercase sentence case, dimmest
 *  text step, tight leading. Keep it to two or three lines. */
export function HelperText({ children }: { children: React.ReactNode }) {
  return <p className="text-[10px] leading-[1.4] text-[var(--prdx-text-4)]">{children}</p>;
}

/** Media tile. The only place blur and translucency are allowed, because there
 *  is an image underneath for them to act on. */
export function GlassCard({
  src,
  name,
  meta,
  action,
}: {
  src?: string;
  name: string;
  meta?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="relative flex aspect-square flex-col justify-end overflow-hidden rounded-[var(--prdx-r-lg)] p-5">
      {src ? (
        <img src={src} alt={name} className="absolute inset-0 size-full object-cover" />
      ) : (
        <div className="absolute inset-0 bg-[var(--prdx-surface)]" />
      )}
      <div className="absolute inset-0 bg-neutral-800/10 backdrop-blur-lg" />
      {action && (
        <div className="absolute left-1/2 top-1/2 flex size-16 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-black/40 text-white">
          {action}
        </div>
      )}
      <div className="prdx-caption relative text-[12px] uppercase leading-4">
        <div className="text-white">{name}</div>
        {meta && <div className="text-white/40">{meta}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 2. DERIVED                                                          */
/* These are not in the Figma source. Each one is assembled from the    */
/* primitives above so it inherits the same rules. Flag them when used  */
/* so they can be checked against the real kit.                         */
/* ------------------------------------------------------------------ */

/** Label above a control. Pairs with Input, Select and anything custom. */
export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-start justify-between">
        <span className={LABEL}>{label}</span>
        {hint && <span className="text-[10px] text-[var(--prdx-text-4)]">{hint}</span>}
      </div>
      {children}
    </div>
  );
}

/** Text entry. Same sunken well as a slider track, so forms and controls read
 *  as one family. */
export function Input({
  value,
  placeholder,
  onChange,
}: {
  value?: string;
  placeholder?: string;
  onChange?: (v: string) => void;
}) {
  return (
    <input
      value={value}
      placeholder={placeholder}
      onChange={(e) => onChange?.(e.target.value)}
      className="w-full rounded-[var(--prdx-r-md)] border border-[var(--prdx-border)] bg-[var(--prdx-sunken)] px-3 py-2 text-[11px] text-[var(--prdx-text)] outline-none placeholder:text-[var(--prdx-text-4)] focus:border-[var(--prdx-border-strong)]"
    />
  );
}

/** Dropdown. The caret is drawn, not imported — no icon libraries in this
 *  system. */
export function Select({
  value,
  options,
  onChange,
}: {
  value: string;
  options: string[];
  onChange?: (v: string) => void;
}) {
  return (
    <div className="relative">
      <select
        value={value}
        onChange={(e) => onChange?.(e.target.value)}
        className="w-full appearance-none rounded-[var(--prdx-r-md)] border border-[var(--prdx-border)] bg-[var(--prdx-sunken)] px-3 py-2 text-[11px] uppercase text-[var(--prdx-text)] outline-none focus:border-[var(--prdx-border-strong)]"
      >
        {options.map((o) => (
          <option key={o} value={o} className="bg-[var(--prdx-surface)]">
            {o}
          </option>
        ))}
      </select>
      <span className="pointer-events-none absolute right-3 top-1/2 size-1.5 -translate-y-1/2 rotate-45 border-b border-r border-[var(--prdx-text-3)]" />
    </div>
  );
}

/** Binary switch as a two-slot track. Reads like the ON badge it descends
 *  from. */
export function Toggle({ checked, onChange }: { checked: boolean; onChange?: (v: boolean) => void }) {
  return (
    <button
      type="button"
      onClick={() => onChange?.(!checked)}
      className={cx(
        'flex h-4 w-7 items-center rounded-full p-0.5 transition-colors',
        checked ? 'bg-[var(--prdx-accent)]' : 'border border-[var(--prdx-border)] bg-[var(--prdx-sunken)]'
      )}
    >
      <span
        className={cx(
          'size-3 rounded-full transition-transform',
          checked ? 'translate-x-3 bg-[var(--prdx-accent-ink)]' : 'bg-[var(--prdx-text-4)]'
        )}
      />
    </button>
  );
}

/** Key/value line. Numerics right-aligned in white, label left in muted —
 *  the same contract as a slider header, extended to readouts. */
export function StatRow({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between border-b border-[var(--prdx-border)] py-2 last:border-0">
      <span className={LABEL}>{label}</span>
      <span className={VALUE}>{value}</span>
    </div>
  );
}

/** Table. Hairline rules only, numerics right-aligned, header in micro caps. */
export function DataTable({
  columns,
  rows,
  align = [],
}: {
  columns: string[];
  rows: React.ReactNode[][];
  align?: ('left' | 'right')[];
}) {
  return (
    <table className="w-full border-collapse">
      <thead>
        <tr>
          {columns.map((c, i) => (
            <th
              key={c}
              className={cx('border-b border-[var(--prdx-border)] pb-2', LABEL, align[i] === 'right' ? 'text-right' : 'text-left')}
            >
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r, ri) => (
          <tr key={ri}>
            {r.map((cell, ci) => (
              <td
                key={ci}
                className={cx(
                  'border-b border-[var(--prdx-border)] py-2 text-[11px] text-[var(--prdx-text)]',
                  align[ci] === 'right' ? 'text-right' : 'text-left'
                )}
              >
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Overlay. A lifted Panel on a plain scrim — no extra blur, no scale-in. */
export function Modal({
  title,
  open,
  onClose,
  children,
  footer,
}: {
  title: string;
  open: boolean;
  onClose?: () => void;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6" onClick={onClose}>
      <div className="w-full max-w-sm" onClick={(e) => e.stopPropagation()}>
        <Panel title={title} lift meta={<button onClick={onClose}>×</button>}>
          {children}
          {footer && <div className="flex gap-2 pt-1">{footer}</div>}
        </Panel>
      </div>
    </div>
  );
}

/** Nothing-here state. Helper copy plus one ghost action, never an
 *  illustration. */
export function EmptyState({ message, action }: { message: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 py-8 text-center">
      <HelperText>{message}</HelperText>
      {action}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* 3. LAYOUT                                                           */
/* ------------------------------------------------------------------ */

/** Full-bleed black canvas with the dot field. Wrap the whole app in this. */
export function Canvas({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cx('prdx prdx-dots min-h-screen w-full', className)}>{children}</div>;
}

/** 240px control column. Panels inside are separated by 24px. */
export function Column({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cx('flex w-60 shrink-0 flex-col gap-6', className)}>{children}</div>;
}

/** Rule-of-thirds overlay for anything image-like. Purely visual. */
export function GridOverlay({ divisions = 3 }: { divisions?: number }) {
  const lines = Array.from({ length: divisions - 1 });
  return (
    <div className="pointer-events-none absolute inset-0">
      {lines.map((_, i) => (
        <span
          key={`v${i}`}
          className="absolute inset-y-0 border-l border-[var(--prdx-hairline)]"
          style={{ left: `${((i + 1) / divisions) * 100}%` }}
        />
      ))}
      {lines.map((_, i) => (
        <span
          key={`h${i}`}
          className="absolute inset-x-0 border-t border-[var(--prdx-hairline)]"
          style={{ top: `${((i + 1) / divisions) * 100}%` }}
        />
      ))}
    </div>
  );
}
