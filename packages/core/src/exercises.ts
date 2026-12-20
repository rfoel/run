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
  /** How to do it, one or two short pt-BR sentences. Also the watch step's note. */
  how: string;
};

export const EXERCISES = {
  // Upper body
  push_up: { label: "Flexão", category: "PUSH_UP", name: "PUSH_UP", group: "superiores", how: "Mãos na largura dos ombros, corpo reto da cabeça ao calcanhar; desce o peito até perto do chão e empurra." },
  knee_push_up: { label: "Flexão com joelhos", category: "PUSH_UP", name: "KNEELING_PUSH_UP", group: "superiores", how: "Flexão com os joelhos no chão; quadril alinhado com tronco, desce o peito e empurra." },
  incline_push_up: { label: "Flexão inclinada", category: "PUSH_UP", name: "INCLINE_PUSH_UP", group: "superiores", how: "Mãos apoiadas numa superfície alta (sofá, parede, mesa firme); corpo reto, desce o peito e empurra. Mais fácil que a flexão." },
  wide_push_up: { label: "Flexão aberta", category: "PUSH_UP", name: "WIDE_HANDS_PUSH_UP", group: "superiores", how: "Flexão com as mãos bem mais abertas que os ombros; foca mais no peito." },
  diamond_push_up: { label: "Flexão diamante", category: "PUSH_UP", name: "DIAMOND_PUSH_UP", group: "superiores", how: "Flexão com as mãos juntas sob o peito, polegares e indicadores formando um losango; foca no tríceps." },
  pike_push_up: { label: "Flexão pike", category: "PUSH_UP", name: "PIKE_PUSH_UP", group: "superiores", how: "Quadril alto formando um V invertido; dobra os cotovelos levando a cabeça em direção ao chão e empurra. Trabalha ombros." },
  shoulder_tap_push_up: { label: "Flexão com toque no ombro", category: "PUSH_UP", name: "SHOULDER_TAPPING_PUSH_UP", group: "superiores", how: "Faz uma flexão e, no alto, toca o ombro oposto com uma mão, depois com a outra, sem girar o quadril." },
  bench_dip: { label: "Tríceps na cadeira", category: "TRICEPS_EXTENSION", name: "BENCH_DIP", group: "superiores", how: "Mãos na borda de uma cadeira atrás de você, pernas à frente; dobra os cotovelos descendo o quadril e sobe." },
  superman: { label: "Super-homem", category: "HYPEREXTENSION", name: "SUPERMAN_FROM_FLOOR", group: "superiores", how: "Deitado de bruços, braços estendidos à frente; eleva braços, peito e pernas do chão ao mesmo tempo, segura 1–2 s e desce." },

  // Lower body
  squat: { label: "Agachamento", category: "SQUAT", name: "AIR_SQUAT", group: "inferiores", how: "Pés na largura dos ombros; leva o quadril para trás e para baixo até as coxas ficarem paralelas ao chão, peito alto, e sobe." },
  sumo_squat: { label: "Agachamento sumô", category: "SQUAT", name: "SUMO_SQUAT", group: "inferiores", how: "Agachamento com os pés bem afastados e pontas para fora; joelhos acompanham a direção dos pés." },
  jump_squat: { label: "Agachamento com salto", category: "PLYO", name: "BODY_WEIGHT_JUMP_SQUAT", group: "inferiores", how: "Agacha e sobe explodindo num salto; aterrissa macio já descendo para o próximo." },
  pistol_squat: { label: "Agachamento pistol", category: "SQUAT", name: "PISTOL_SQUAT", group: "inferiores", how: "Agachamento numa perna só, a outra estendida à frente. Comece segurando num apoio ou descendo até um sofá." },
  wall_sit: { label: "Cadeirinha na parede", category: "SQUAT", name: "BODY_WEIGHT_WALL_SQUAT", group: "inferiores", how: "Costas apoiadas na parede, desce até os joelhos formarem 90° e segura a posição." },
  lunge: { label: "Afundo", category: "LUNGE", name: "LUNGE", group: "inferiores", how: "Dá um passo à frente e desce até os dois joelhos formarem 90°, joelho de trás perto do chão; volta e alterna as pernas." },
  walking_lunge: { label: "Afundo caminhando", category: "LUNGE", name: "WALKING_LUNGE", group: "inferiores", how: "Afundo andando para frente: a cada passo desce até 90° e já leva a perna de trás para o próximo passo." },
  side_lunge: { label: "Afundo lateral", category: "LUNGE", name: "SIDE_LUNGE", group: "inferiores", how: "Dá um passo largo para o lado e senta o quadril sobre essa perna, a outra estendida; volta e alterna." },
  curtsy_lunge: { label: "Afundo cruzado", category: "LUNGE", name: "CURTSY_LUNGE", group: "inferiores", how: "Leva uma perna para trás cruzando atrás da outra, como uma reverência, e desce; volta e alterna. Trabalha glúteo médio." },
  jump_lunge: { label: "Afundo com salto", category: "PLYO", name: "ALTERNATING_JUMP_LUNGE", group: "inferiores", how: "Em posição de afundo, salta e troca as pernas no ar, aterrissando no afundo do outro lado." },
  step_up: { label: "Subida no degrau", category: "SQUAT", name: "STEP_UP", group: "inferiores", how: "Sobe num degrau firme com uma perna, empurrando pelo calcanhar até ficar em pé; desce controlado e alterna." },
  glute_bridge: { label: "Ponte de glúteo", category: "HIP_RAISE", name: "HIP_RAISE", group: "inferiores", how: "Deitado de costas, joelhos dobrados e pés no chão; eleva o quadril até alinhar joelhos, quadril e ombros, aperta o glúteo em cima e desce." },
  single_leg_glute_bridge: { label: "Ponte unilateral", category: "HIP_RAISE", name: "SINGLE_LEG_HIP_RAISE", group: "inferiores", how: "Ponte de glúteo com um pé só no chão e a outra perna estendida no ar; quadril sobe sem torcer." },
  calf_raise: { label: "Panturrilha em pé", category: "CALF_RAISE", name: "STANDING_CALF_RAISE", group: "inferiores", how: "Em pé, sobe na ponta dos pés o mais alto que der, segura 1 s e desce devagar. Na borda de um degrau fica mais difícil." },
  single_leg_calf_raise: { label: "Panturrilha unilateral", category: "CALF_RAISE", name: "SINGLE_LEG_STANDING_CALF_RAISE", group: "inferiores", how: "Elevação de panturrilha em uma perna só, apoiando a mão na parede para equilíbrio; desce devagar." },
  side_leg_raise: { label: "Abdução deitado", category: "HIP_STABILITY", name: "SIDE_LYING_LEG_RAISE", group: "inferiores", how: "Deitado de lado, perna de baixo dobrada; eleva a perna de cima estendida, ponta do pé para frente, e desce devagar." },
  fire_hydrant: { label: "Fire hydrant", category: "HIP_STABILITY", name: "FIRE_HYDRANT_KICKS", group: "inferiores", how: "De quatro apoios, eleva uma perna dobrada para o lado até a altura do quadril, sem girar o tronco; desce e repete." },

  // Core
  plank: { label: "Prancha", category: "PLANK", name: "PLANK", group: "core", how: "Antebraços no chão sob os ombros, corpo reto da cabeça aos pés; contrai abdômen e glúteo e segura sem deixar o quadril cair." },
  side_plank: { label: "Prancha lateral", category: "PLANK", name: "SIDE_PLANK", group: "core", how: "Deitado de lado, apoia o antebraço e a lateral do pé; eleva o quadril formando uma linha reta e segura. Depois o outro lado." },
  plank_shoulder_tap: { label: "Prancha com toque no ombro", category: "PLANK", name: "STRAIGHT_ARM_PLANK_WITH_SHOULDER_TOUCH", group: "core", how: "Em prancha com braços estendidos, toca o ombro oposto com uma mão de cada vez, sem balançar o quadril." },
  mountain_climber: { label: "Escalador", category: "PLANK", name: "MOUNTAIN_CLIMBER", group: "core", how: "Em prancha com braços estendidos, leva um joelho ao peito e alterna rápido, como se corresse no lugar." },
  crunch: { label: "Abdominal", category: "CRUNCH", name: "CRUNCH", group: "core", how: "Deitado de costas, joelhos dobrados; tira os ombros do chão contraindo o abdômen, sem puxar o pescoço, e desce." },
  bicycle_crunch: { label: "Abdominal bicicleta", category: "CRUNCH", name: "BICYCLE_CRUNCH", group: "core", how: "Deitado, mãos atrás da cabeça; leva o cotovelo ao joelho oposto enquanto estende a outra perna, alternando como pedalar." },
  reverse_crunch: { label: "Abdominal reverso", category: "CRUNCH", name: "REVERSE_CRUNCH", group: "core", how: "Deitado de costas, pernas dobradas no ar; enrola o quadril tirando-o do chão em direção ao peito e desce devagar." },
  flutter_kicks: { label: "Tesoura (flutter kick)", category: "CRUNCH", name: "FLUTTER_KICKS", group: "core", how: "Deitado de costas, lombar colada no chão, pernas estendidas um pouco elevadas; alterna chutes curtos para cima e para baixo." },
  hollow_rock: { label: "Hollow rock", category: "CRUNCH", name: "HOLLOW_ROCK", group: "core", how: "Deitado, braços acima da cabeça e pernas estendidas, tudo levemente elevado em forma de banana; balança para frente e para trás." },
  sit_up: { label: "Abdominal completo", category: "SIT_UP", name: "SIT_UP", group: "core", how: "Deitado, joelhos dobrados e pés no chão; sobe o tronco inteiro até sentar e desce controlado." },
  v_up: { label: "Canivete (V-up)", category: "SIT_UP", name: "V_UP", group: "core", how: "Deitado, braços acima da cabeça; sobe pernas e tronco ao mesmo tempo tentando tocar os pés, formando um V, e desce." },
  russian_twist: { label: "Russian twist", category: "CORE", name: "RUSSIAN_TWIST", group: "core", how: "Sentado, tronco inclinado para trás e pés levemente elevados (ou no chão); gira o tronco levando as mãos de um lado ao outro." },
  leg_raise: { label: "Elevação de pernas", category: "LEG_RAISE", name: "LYING_STRAIGHT_LEG_RAISE", group: "core", how: "Deitado de costas, pernas estendidas; eleva as pernas até a vertical e desce devagar sem encostar no chão, lombar colada." },
  dead_bug: { label: "Dead bug", category: "HIP_STABILITY", name: "DEAD_BUG", group: "core", how: "Deitado, braços para o teto e joelhos a 90° no ar; estende braço e perna opostos até perto do chão, volta e alterna. Lombar colada." },
  bird_dog: { label: "Perdigueiro (bird dog)", category: "HIP_STABILITY", name: "QUADRUPED_WITH_LEG_LIFT", group: "core", how: "De quatro apoios, estende braço e perna opostos até ficarem alinhados com o tronco, segura 1–2 s, volta e alterna." },

  // Full body / cardio
  burpee: { label: "Burpee", category: "TOTAL_BODY", name: "BURPEE", group: "corpo todo", how: "Agacha, mãos no chão, joga os pés para trás em prancha, faz uma flexão, volta os pés e salta com os braços para cima." },
  squat_thrust: { label: "Burpee sem flexão", category: "TOTAL_BODY", name: "SQUAT_THRUSTS", group: "corpo todo", how: "Burpee sem flexão e sem salto: agacha, mãos no chão, joga os pés para trás em prancha, volta e levanta." },
  jumping_jack: { label: "Polichinelo", category: "CARDIO", name: "JUMPING_JACKS", group: "corpo todo", how: "Salta abrindo pernas e levando os braços acima da cabeça; salta de volta fechando." },
  squat_jack: { label: "Polichinelo agachado", category: "CARDIO", name: "SQUAT_JACKS", group: "corpo todo", how: "Em posição de meio agachamento, salta abrindo e fechando as pernas sem subir o tronco." },
  star_jump: { label: "Salto estrela", category: "PLYO", name: "STAR_JUMP_SQUATS", group: "corpo todo", how: "Agacha e salta explodindo, abrindo braços e pernas no ar em forma de estrela; aterrissa macio." },
  skater: { label: "Patinador", category: "PLYO", name: "LATERAL_LEAP_AND_HOP", group: "corpo todo", how: "Salta de lado para uma perna, a outra cruza atrás, como um patinador; alterna de um lado ao outro." },
  high_knees: { label: "Skipping alto", category: "WARM_UP", name: "WALKING_HIGH_KNEES", group: "corpo todo", how: "Corre no lugar elevando os joelhos até a altura do quadril, braços acompanhando, rápido." },
  bear_crawl: { label: "Caminhada do urso", category: "PLANK", name: "BEAR_CRAWL", group: "corpo todo", how: "De quatro com joelhos um pouco elevados do chão; anda para frente movendo mão e pé opostos, costas retas." },
  inchworm: { label: "Inchworm", category: "CORE", name: "INCHWORM", group: "corpo todo", how: "Em pé, dobra o tronco e apoia as mãos no chão; anda com as mãos até a prancha, volta andando com as mãos e levanta." },

  // Mobility / warmup
  leg_swings: { label: "Balanço de pernas", category: "WARM_UP", name: "FORWARD_AND_BACKWARD_LEG_SWINGS", group: "mobilidade", how: "Apoiado numa parede, balança uma perna para frente e para trás de forma solta e crescente; depois de lado a lado. Troca a perna." },
  arm_circles: { label: "Círculos de braço", category: "WARM_UP", name: "ARM_CIRCLES", group: "mobilidade", how: "Braços estendidos para os lados, faz círculos pequenos aumentando aos poucos; depois inverte o sentido." },
  cat_cow: { label: "Gato-vaca", category: "WARM_UP", name: "STRETCH_CAT_COW", group: "mobilidade", how: "De quatro apoios: arredonda as costas olhando para o umbigo (gato), depois afunda a lombar olhando para frente (vaca). Lento, com a respiração." },
  hip_flexor_stretch: { label: "Alongamento flexor do quadril", category: "WARM_UP", name: "STRETCH_LUNGING_HIP_FLEXOR", group: "mobilidade", how: "Ajoelhado em afundo, joelho de trás no chão; empurra o quadril para frente até sentir a frente do quadril de trás esticar. Troca o lado." },
  hamstring_stretch: { label: "Alongamento posterior", category: "WARM_UP", name: "STRETCH_HAMSTRING", group: "mobilidade", how: "Uma perna estendida à frente com o calcanhar no chão; inclina o tronco à frente com as costas retas até sentir atrás da coxa." },
  calf_stretch: { label: "Alongamento panturrilha", category: "WARM_UP", name: "STRETCH_CALF", group: "mobilidade", how: "Mãos na parede, uma perna atrás estendida com o calcanhar no chão; inclina para frente até sentir a panturrilha." },
  pigeon_stretch: { label: "Pombo (pigeon)", category: "WARM_UP", name: "STRETCH_PIGEON_POSE", group: "mobilidade", how: "Uma perna dobrada à frente no chão, canela atravessada, a outra estendida para trás; inclina o tronco sobre a perna da frente. Alonga glúteo." },
} as const satisfies Record<string, Exercise>;

export type ExerciseKey = keyof typeof EXERCISES;

export const EXERCISE_KEYS = Object.keys(EXERCISES) as [ExerciseKey, ...ExerciseKey[]];

export function exercise(key: string | undefined): Exercise | undefined {
  return key && key in EXERCISES ? EXERCISES[key as ExerciseKey] : undefined;
}

/** A YouTube search for the move, to see it done. */
/**
 * Exercises with a 3D animation in /exercises/ybot.glb (clip named by key),
 * built by tools/exercises/build.py. Shown at /exercicios/:key.
 */
export const ANIMATED_EXERCISES: ReadonlySet<string> = new Set([
  "squat",
  "push_up",
  "plank",
  "glute_bridge",
  "cat_cow",
  "lunge",
]);

export function exerciseVideoUrl(key: string): string {
  const q = `${exerciseLabel(key)} exercício como fazer`;
  return `https://www.youtube.com/results?search_query=${encodeURIComponent(q)}`;
}

/** pt-BR name of an exercise key, or the key itself when unknown. */
export function exerciseLabel(key: string | undefined): string | undefined {
  if (!key) return undefined;
  return exercise(key)?.label ?? key.replaceAll("_", " ");
}
