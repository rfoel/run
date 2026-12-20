import { exerciseLabel } from "./exercises.ts";
import type {
  Duration,
  StepSpec,
  StructuredWorkout,
  WorkoutElement,
} from "./workoutTypes.ts";

// Plain-text views of a structured workout, shared by the web, the MCP tools
// and the analysis prompt. No I/O, so the web bundle can import it.

const pace = (sec: number) =>
  `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, "0")}`;

/** "1 km", "400 m", "12 min", "1min30". */
export function durationText(d: Duration): string {
  switch (d.kind) {
    case "distance":
      return d.meters >= 1000 && d.meters % 100 === 0
        ? `${(d.meters / 1000).toLocaleString("pt-BR")} km`
        : `${d.meters} m`;
    case "time":
      return d.seconds >= 60 && d.seconds % 60 === 0
        ? `${d.seconds / 60} min`
        : d.seconds > 60
          ? `${Math.floor(d.seconds / 60)}min${String(d.seconds % 60).padStart(2, "0")}`
          : `${d.seconds} s`;
    case "reps":
      return `${d.reps} reps`;
    case "lap":
      return "até apertar lap";
  }
}

/** The step's pace or heart-rate target, e.g. "4:30–4:45/km", else undefined. */
export function targetText(s: StepSpec): string | undefined {
  if (s.paceFastSec && s.paceSlowSec)
    return `${pace(Math.min(s.paceFastSec, s.paceSlowSec))}–${pace(Math.max(s.paceFastSec, s.paceSlowSec))}/km`;
  if (s.paceTargetSec) return `${pace(s.paceTargetSec)}/km`;
  if (s.hrLowBpm && s.hrHighBpm) return `${s.hrLowBpm}–${s.hrHighBpm} bpm`;
  if (s.hrZone) return `Z${s.hrZone}`;
  return undefined;
}

const KIND_LABEL: Record<StepSpec["kind"], string> = {
  warmup: "Aquec.",
  run: "",
  recovery: "",
  cooldown: "Desaq.",
  rest: "parado",
  exercise: "",
};

function stepText(s: StepSpec): string {
  const target = targetText(s);
  const base = `${durationText(s.duration)}${target ? ` @ ${target}` : ""}`;
  switch (s.kind) {
    case "warmup":
    case "cooldown":
      return `${KIND_LABEL[s.kind]} ${base}`;
    case "recovery":
      return `${base} trote`;
    case "rest":
      return `${base} parado`;
    case "run":
      return base;
    case "exercise":
      return `${base} ${exerciseLabel(s.exercise) ?? s.notes ?? "exercício"}`;
  }
}

function elementText(el: WorkoutElement): string | undefined {
  if (el.repeat && el.steps?.length) {
    const inner = el.steps.map(stepText).join(" + ");
    return el.steps.length > 1
      ? `${el.repeat}× (${inner})`
      : `${el.repeat}× ${inner}`;
  }
  if (el.kind && el.duration) return stepText(el as StepSpec);
  return undefined;
}

/**
 * One line, e.g. "Aquec. 2 km · 6× (1000 m @ 4:30–4:45/km + 90 s trote) · Desaq. 1 km",
 * or "3× (15 reps Flexão + 40 s Prancha + 60 s parado)".
 */
export function describeWorkout(w: StructuredWorkout): string {
  return w.elements
    .map(elementText)
    .filter((t): t is string => !!t)
    .join(" · ");
}

/** Total distance in metres when every step is distance-based, else undefined. */
export function workoutDistance(w: StructuredWorkout): number | undefined {
  let total = 0;
  for (const el of w.elements) {
    const steps =
      el.repeat && el.steps?.length
        ? el.steps
        : el.kind && el.duration
          ? [el as StepSpec]
          : [];
    const times = el.repeat && el.steps?.length ? el.repeat : 1;
    for (const s of steps) {
      if (s.duration.kind !== "distance") return undefined;
      // The trailing recovery after the last rep is skipped on the watch.
      const reps =
        el.repeat && (s.kind === "recovery" || s.kind === "rest") && s === steps[steps.length - 1]
          ? times - 1
          : times;
      total += s.duration.meters * reps;
    }
  }
  return total > 0 ? total : undefined;
}

/** Rough seconds per rep, to estimate how long a strength set takes. */
const SECONDS_PER_REP = 3;

/**
 * Estimated duration in seconds when no step is distance- or lap-based (reps
 * count {@link SECONDS_PER_REP} each), else undefined. Strength workouts use it
 * as their planned volume.
 */
export function workoutSeconds(w: StructuredWorkout): number | undefined {
  let total = 0;
  for (const el of w.elements) {
    const isRepeat = !!(el.repeat && el.steps?.length);
    const steps = isRepeat
      ? el.steps!
      : el.kind && el.duration
        ? [el as StepSpec]
        : [];
    const times = isRepeat ? el.repeat! : 1;
    for (const s of steps) {
      const d = s.duration;
      const sec =
        d.kind === "time"
          ? d.seconds
          : d.kind === "reps"
            ? d.reps * SECONDS_PER_REP
            : undefined;
      if (sec == null) return undefined;
      const reps =
        isRepeat && (s.kind === "recovery" || s.kind === "rest") && s === steps[steps.length - 1]
          ? times - 1
          : times;
      total += sec * reps;
    }
  }
  return total > 0 ? Math.round(total) : undefined;
}
