// No-equipment exercises the coach can prescribe, each mapped to Garmin's
// exercise catalog (category + exerciseName, from
// connect.garmin.com/web-data/exercises/Exercises.json) so the watch shows the
// move by name and counts its reps. Pure data, so the web can import it.
//
// Mirrored by ios/Shared/Exercises.swift — keep the labels in step.

export type Exercise = {
  /** pt-BR name shown in the app. */
  label: string;
  /** Garmin exercise category, e.g. "PUSH_UP". */
  category: string;
  /** Garmin exercise name within the category. */
  name: string;
  group: "superiores" | "inferiores" | "core" | "corpo todo" | "mobilidade";
};

export const EXERCISES = {
  // Upper body
  push_up: { label: "Flexão", category: "PUSH_UP", name: "PUSH_UP", group: "superiores" },
  knee_push_up: { label: "Flexão com joelhos", category: "PUSH_UP", name: "KNEELING_PUSH_UP", group: "superiores" },
  incline_push_up: { label: "Flexão inclinada", category: "PUSH_UP", name: "INCLINE_PUSH_UP", group: "superiores" },
  wide_push_up: { label: "Flexão aberta", category: "PUSH_UP", name: "WIDE_HANDS_PUSH_UP", group: "superiores" },
  diamond_push_up: { label: "Flexão diamante", category: "PUSH_UP", name: "DIAMOND_PUSH_UP", group: "superiores" },
  pike_push_up: { label: "Flexão pike", category: "PUSH_UP", name: "PIKE_PUSH_UP", group: "superiores" },
  shoulder_tap_push_up: { label: "Flexão com toque no ombro", category: "PUSH_UP", name: "SHOULDER_TAPPING_PUSH_UP", group: "superiores" },
  bench_dip: { label: "Tríceps na cadeira", category: "TRICEPS_EXTENSION", name: "BENCH_DIP", group: "superiores" },
  superman: { label: "Super-homem", category: "HYPEREXTENSION", name: "SUPERMAN_FROM_FLOOR", group: "superiores" },

  // Lower body
  squat: { label: "Agachamento", category: "SQUAT", name: "AIR_SQUAT", group: "inferiores" },
  sumo_squat: { label: "Agachamento sumô", category: "SQUAT", name: "SUMO_SQUAT", group: "inferiores" },
  jump_squat: { label: "Agachamento com salto", category: "PLYO", name: "BODY_WEIGHT_JUMP_SQUAT", group: "inferiores" },
  pistol_squat: { label: "Agachamento pistol", category: "SQUAT", name: "PISTOL_SQUAT", group: "inferiores" },
  wall_sit: { label: "Cadeirinha na parede", category: "SQUAT", name: "BODY_WEIGHT_WALL_SQUAT", group: "inferiores" },
  lunge: { label: "Afundo", category: "LUNGE", name: "LUNGE", group: "inferiores" },
  walking_lunge: { label: "Afundo caminhando", category: "LUNGE", name: "WALKING_LUNGE", group: "inferiores" },
  side_lunge: { label: "Afundo lateral", category: "LUNGE", name: "SIDE_LUNGE", group: "inferiores" },
  curtsy_lunge: { label: "Afundo cruzado", category: "LUNGE", name: "CURTSY_LUNGE", group: "inferiores" },
  jump_lunge: { label: "Afundo com salto", category: "PLYO", name: "ALTERNATING_JUMP_LUNGE", group: "inferiores" },
  step_up: { label: "Subida no degrau", category: "SQUAT", name: "STEP_UP", group: "inferiores" },
  glute_bridge: { label: "Ponte de glúteo", category: "HIP_RAISE", name: "HIP_RAISE", group: "inferiores" },
  single_leg_glute_bridge: { label: "Ponte unilateral", category: "HIP_RAISE", name: "SINGLE_LEG_HIP_RAISE", group: "inferiores" },
  calf_raise: { label: "Panturrilha em pé", category: "CALF_RAISE", name: "STANDING_CALF_RAISE", group: "inferiores" },
  single_leg_calf_raise: { label: "Panturrilha unilateral", category: "CALF_RAISE", name: "SINGLE_LEG_STANDING_CALF_RAISE", group: "inferiores" },
  side_leg_raise: { label: "Abdução deitado", category: "HIP_STABILITY", name: "SIDE_LYING_LEG_RAISE", group: "inferiores" },
  fire_hydrant: { label: "Fire hydrant", category: "HIP_STABILITY", name: "FIRE_HYDRANT_KICKS", group: "inferiores" },

  // Core
  plank: { label: "Prancha", category: "PLANK", name: "PLANK", group: "core" },
  side_plank: { label: "Prancha lateral", category: "PLANK", name: "SIDE_PLANK", group: "core" },
  plank_shoulder_tap: { label: "Prancha com toque no ombro", category: "PLANK", name: "STRAIGHT_ARM_PLANK_WITH_SHOULDER_TOUCH", group: "core" },
  mountain_climber: { label: "Escalador", category: "PLANK", name: "MOUNTAIN_CLIMBER", group: "core" },
  crunch: { label: "Abdominal", category: "CRUNCH", name: "CRUNCH", group: "core" },
  bicycle_crunch: { label: "Abdominal bicicleta", category: "CRUNCH", name: "BICYCLE_CRUNCH", group: "core" },
  reverse_crunch: { label: "Abdominal reverso", category: "CRUNCH", name: "REVERSE_CRUNCH", group: "core" },
  flutter_kicks: { label: "Tesoura (flutter kick)", category: "CRUNCH", name: "FLUTTER_KICKS", group: "core" },
  hollow_rock: { label: "Hollow rock", category: "CRUNCH", name: "HOLLOW_ROCK", group: "core" },
  sit_up: { label: "Abdominal completo", category: "SIT_UP", name: "SIT_UP", group: "core" },
  v_up: { label: "Canivete (V-up)", category: "SIT_UP", name: "V_UP", group: "core" },
  russian_twist: { label: "Russian twist", category: "CORE", name: "RUSSIAN_TWIST", group: "core" },
  leg_raise: { label: "Elevação de pernas", category: "LEG_RAISE", name: "LYING_STRAIGHT_LEG_RAISE", group: "core" },
  dead_bug: { label: "Dead bug", category: "HIP_STABILITY", name: "DEAD_BUG", group: "core" },
  bird_dog: { label: "Perdigueiro (bird dog)", category: "HIP_STABILITY", name: "QUADRUPED_WITH_LEG_LIFT", group: "core" },

  // Full body / cardio
  burpee: { label: "Burpee", category: "TOTAL_BODY", name: "BURPEE", group: "corpo todo" },
  squat_thrust: { label: "Burpee sem flexão", category: "TOTAL_BODY", name: "SQUAT_THRUSTS", group: "corpo todo" },
  jumping_jack: { label: "Polichinelo", category: "CARDIO", name: "JUMPING_JACKS", group: "corpo todo" },
  squat_jack: { label: "Polichinelo agachado", category: "CARDIO", name: "SQUAT_JACKS", group: "corpo todo" },
  star_jump: { label: "Salto estrela", category: "PLYO", name: "STAR_JUMP_SQUATS", group: "corpo todo" },
  skater: { label: "Patinador", category: "PLYO", name: "LATERAL_LEAP_AND_HOP", group: "corpo todo" },
  high_knees: { label: "Skipping alto", category: "WARM_UP", name: "WALKING_HIGH_KNEES", group: "corpo todo" },
  bear_crawl: { label: "Caminhada do urso", category: "PLANK", name: "BEAR_CRAWL", group: "corpo todo" },
  inchworm: { label: "Inchworm", category: "CORE", name: "INCHWORM", group: "corpo todo" },

  // Mobility / warmup
  leg_swings: { label: "Balanço de pernas", category: "WARM_UP", name: "FORWARD_AND_BACKWARD_LEG_SWINGS", group: "mobilidade" },
  arm_circles: { label: "Círculos de braço", category: "WARM_UP", name: "ARM_CIRCLES", group: "mobilidade" },
  cat_cow: { label: "Gato-vaca", category: "WARM_UP", name: "STRETCH_CAT_COW", group: "mobilidade" },
  hip_flexor_stretch: { label: "Alongamento flexor do quadril", category: "WARM_UP", name: "STRETCH_LUNGING_HIP_FLEXOR", group: "mobilidade" },
  hamstring_stretch: { label: "Alongamento posterior", category: "WARM_UP", name: "STRETCH_HAMSTRING", group: "mobilidade" },
  calf_stretch: { label: "Alongamento panturrilha", category: "WARM_UP", name: "STRETCH_CALF", group: "mobilidade" },
  pigeon_stretch: { label: "Pombo (pigeon)", category: "WARM_UP", name: "STRETCH_PIGEON_POSE", group: "mobilidade" },
} as const satisfies Record<string, Exercise>;

export type ExerciseKey = keyof typeof EXERCISES;

export const EXERCISE_KEYS = Object.keys(EXERCISES) as [ExerciseKey, ...ExerciseKey[]];

export function exercise(key: string | undefined): Exercise | undefined {
  return key && key in EXERCISES ? EXERCISES[key as ExerciseKey] : undefined;
}

/** pt-BR name of an exercise key, or the key itself when unknown. */
export function exerciseLabel(key: string | undefined): string | undefined {
  if (!key) return undefined;
  return exercise(key)?.label ?? key.replaceAll("_", " ");
}
