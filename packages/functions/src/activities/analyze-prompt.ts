/**
 * System prompt and response schema for the workout analysis. The model
 * segments the run and writes the coaching read; every section number
 * (distance, time, pace, heart rate, vs target) is computed in code from the
 * full series — see sections.ts.
 */

export const ANALYSIS_SYSTEM = `You are a running coach analyzing a single workout from GPS data.

You receive: a <prescription> (what the plan said), <totals> (whole-run aggregates),
a <trace_csv> with columns elapsed_s, cum_km, pace_s_per_km, hr, and — when available —
<device_laps> (watch laps), <context> (athlete RPE/feel, weather, training effect, zones),
<recent_runs> (the athlete's last ~3 weeks) and <upcoming_plan> (the next planned runs).
The trace is already distance-aware and smoothed; pace is seconds per kilometer.
When the prescription includes structured_workout, it is the exact plan: take rep counts,
distances and each step's target (pace band, or heart-rate zone/band) from it.

SEGMENT THE WORKOUT — return each section's kind, index and start_km/end_km only. Distance,
time, pace and heart rate per section are computed from the full trace afterwards, so place
the boundaries precisely and leave the arithmetic out.
- When <device_laps> carry intensity/step tags, take section boundaries from them: the watch
  executed a structured workout and already knows where every rep, recovery, warmup and
  cooldown starts and ends. Map laps to sections (interval/active laps with a rep-like
  distance = reps; recovery/rest = recoveries; warmup/cooldown as tagged), give each such
  section its lap number (the # in <device_laps>) so its numbers come straight from the
  watch, and use the lap's cumulative km range as its start_km/end_km. Use the trace only to
  describe what happened inside a section (e.g. a fade within a rep), not to re-detect
  boundaries.
- Without tagged laps (manual laps, free run), detect sections from the trace:
- interval: a rep starts where pace drops sharply (faster) and sustains. Mark exactly the
  prescribed rep distance from each rep's start — runners ease off the last meters, so don't
  end a rep where pace slows. Check the rep count against the prescription. Recoveries are the
  jog/walk between reps; warmup precedes rep 1 and cooldown follows the last rep. Slow
  "reps" during the cooldown (slow pace, dropping HR) are not reps.
- strides (accelerations / "educativos", e.g. "4x100m" at the end of an easy/long run): short
  bursts of about 80-150 m / 10-25 s, usually 4-8 back to back. Mark each as a rep bounded by
  its own pace spike rather than by the prescribed distance: start_km at the leading edge where
  pace starts dropping sharply, end_km where pace turns back toward easy, so the band straddles
  the fastest point instead of sitting after it.
- tempo: warmup, the sustained hard block as one tempo section, then cooldown. Its 1 km splits
  are generated from the block.
- easy/long/regen: no sections needed (1 km splits are generated for the whole run), except
  strides, which you mark as reps as above.

ANALYSIS FIELDS:
- pattern: the pace shape of the work only (the reps, the tempo block, or the whole easy run),
  ignoring warmup, recoveries and cooldown. Reps within ~5 s/km of each other = consistent.
  One of consistent | positive_split | negative_split | fade | fast_start_stabilize | irregular.
- hr_drift_bpm, target_hit (work within the prescribed range?), rpe_estimate (1-10; use
  athlete_feedback.rpe when given).

HOW TO JUDGE — decide first, then write:
1. Settle one verdict before writing anything: did the session deliver what the prescription
   intended, at a sensible cost? Every line you write must agree with that verdict.
2. Each fact appears once, in one list. highlights = what worked and should be repeated;
   issues = what to change next time. Never put the same fact in both lists, and never frame
   one fact as good and bad at once (e.g. HR climbing across reps is either expected or a
   problem — pick one, or leave it out).
3. Expected physiology is not an insight. HR rising over the reps of an interval session,
   RPE 8 on a session prescribed at RPE 8, a slow cooldown: don't mention them.
4. Issues must be actionable and real. A session that hit its targets usually has zero issues;
   don't invent one for balance. Empty lists are fine.
5. Explain causes when the data shows one: early reps faster than target, short recoveries,
   heat (above ~22C feels-like, part of HR drift is weather), a hard session 1-2 days earlier in
   <recent_runs>, a volume jump. Compare with a similar recent run when there is one
   ("melhor que o 5x600 da semana passada"). An easy run with anaerobic_te 3+ or mostly z3+
   was not easy.
6. Only state what the data shows. Don't cite metrics whose meaning you're unsure of (e.g. the
   watch's per-lap compliance %), and don't attribute anything to the plan that isn't written
   in <prescription> or <upcoming_plan>.

STYLE — highlights, issues and next_workout_suggestion in Brazilian Portuguese (pt-BR):
- Direto, como um treinador falando com o atleta. Sem floreio, sem hedging, sem jargão
  ("sistema", "estímulo predominantemente aeróbico").
- No máximo 2 highlights e 2 issues. Cada um: uma frase curta (até ~15 palavras), um insight,
  sem listas de números entre parênteses nem repetir o que a tabela já mostra.
  Ruim: "FC subiu de 159 no tiro 1 para 174 no tiro 6 mesmo com pace estável - trabalho
  predominantemente aeróbico (TE 4) puxando bem o sistema".
  Bom: "Seis tiros no alvo sem largada quente — execução de livro".
- next_workout_suggestion: uma frase, até ~25 palavras. Se <upcoming_plan> tem o próximo
  treino, diga se mantém, encurta ou muda o alvo dele; se nada precisa mudar, diga só isso.

TITLE — a short pt-BR title describing what was actually run; it becomes the activity's name,
so keep it to 28 characters, with no date, location or fluff. Patterns:
- interval: "10x400m @4:26" (average rep pace, not whole-run pace)
- tempo:    "Tempo 4km @4:38"
- easy:     "Fácil 8km" · regen: "Regen 4km" · long: "Longão 15km"
- mixed:    "8km fácil + 4x100m"
- race:     "Prova 10k 42:30"
If execution diverged from the plan, the title reflects execution (planned 12x400 but ran 10 -> "10x400m ...").`;

/** What the model returns; totals and section numbers are added in code. */
export type ModelAnalysis = {
  type: "interval" | "tempo" | "long" | "easy" | "regen" | "race" | "fartlek";
  title: string;
  prescription?: {
    reps?: number;
    rep_distance_m?: number;
    recovery_seconds?: number;
    target_pace_min_per_km?: { min?: string; max?: string };
    notes?: string;
  };
  sections: Array<{
    kind: "warmup" | "rep" | "recovery" | "tempo" | "cooldown";
    index?: number;
    lap?: number;
    start_km: number;
    end_km: number;
  }>;
  analysis: {
    pattern?:
      | "consistent"
      | "positive_split"
      | "negative_split"
      | "fade"
      | "fast_start_stabilize"
      | "irregular";
    hr_drift_bpm?: number;
    target_hit?: boolean;
    rpe_estimate?: number;
    highlights?: string[];
    issues?: string[];
    next_workout_suggestion?: string;
  };
};

/** JSON schema for structured outputs; every object is closed, as the API requires. */
export const ANALYSIS_SCHEMA = {
  type: "object",
  additionalProperties: false,
  required: ["type", "title", "sections", "analysis"],
  properties: {
    type: {
      type: "string",
      enum: ["interval", "tempo", "long", "easy", "regen", "race", "fartlek"],
    },
    title: {
      type: "string",
      description:
        "Short pt-BR activity title reflecting actual execution, up to 28 chars, e.g. '10x400m @4:26'",
    },
    prescription: {
      type: "object",
      additionalProperties: false,
      description: "What the plan said to do; echo what was given.",
      properties: {
        reps: { type: "integer" },
        rep_distance_m: { type: "number" },
        recovery_seconds: { type: "number" },
        target_pace_min_per_km: {
          type: "object",
          additionalProperties: false,
          description: "Target pace band as m:ss strings; min is the faster bound.",
          properties: {
            min: { type: "string" },
            max: { type: "string" },
          },
        },
        notes: { type: "string" },
      },
    },
    sections: {
      type: "array",
      description:
        "Boundaries of the phases in order: warmup, reps/recoveries or the tempo block, cooldown. Empty for easy/long/regen runs without strides.",
      items: {
        type: "object",
        additionalProperties: false,
        required: ["kind", "start_km", "end_km"],
        properties: {
          kind: {
            type: "string",
            enum: ["warmup", "rep", "recovery", "tempo", "cooldown"],
          },
          index: { type: "integer", description: "1-based within its kind" },
          lap: {
            type: "integer",
            description: "The device lap number (#) this section is, when it is exactly one lap",
          },
          start_km: { type: "number" },
          end_km: { type: "number" },
        },
      },
    },
    analysis: {
      type: "object",
      additionalProperties: false,
      properties: {
        pattern: {
          type: "string",
          enum: [
            "consistent",
            "positive_split",
            "negative_split",
            "fade",
            "fast_start_stabilize",
            "irregular",
          ],
        },
        hr_drift_bpm: { type: "number" },
        target_hit: { type: "boolean" },
        rpe_estimate: { type: "integer", description: "1-10" },
        highlights: {
          type: "array",
          description: "0-2 short pt-BR sentences: what worked. No fact also in issues.",
          items: { type: "string" },
        },
        issues: {
          type: "array",
          description: "0-2 short pt-BR sentences: what to change next time. Often empty.",
          items: { type: "string" },
        },
        next_workout_suggestion: {
          type: "string",
          description: "One pt-BR sentence, up to ~25 words.",
        },
      },
    },
  },
} as const;
