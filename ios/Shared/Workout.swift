import Foundation

// Mirrors @run/core/workoutTypes and the text views in @run/core/workoutText.

struct WorkoutDuration: Codable, Hashable {
    let kind: String // "time" | "distance" | "reps" | "lap"
    var seconds: Double?
    var meters: Double?
    var reps: Int?
}

struct WorkoutStep: Codable, Hashable {
    var kind: String?
    var duration: WorkoutDuration?
    var paceTargetSec: Double?
    var paceFastSec: Double?
    var paceSlowSec: Double?
    var hrZone: Int?
    var hrLowBpm: Int?
    var hrHighBpm: Int?
    var exercise: String?
    var notes: String?
}

struct WorkoutElement: Codable, Hashable {
    var kind: String?
    var duration: WorkoutDuration?
    var paceTargetSec: Double?
    var paceFastSec: Double?
    var paceSlowSec: Double?
    var hrZone: Int?
    var hrLowBpm: Int?
    var hrHighBpm: Int?
    var exercise: String?
    var notes: String?
    var `repeat`: Int?
    var steps: [WorkoutStep]?

    var asStep: WorkoutStep {
        WorkoutStep(kind: kind, duration: duration, paceTargetSec: paceTargetSec, paceFastSec: paceFastSec,
                    paceSlowSec: paceSlowSec, hrZone: hrZone, hrLowBpm: hrLowBpm, hrHighBpm: hrHighBpm,
                    exercise: exercise, notes: notes)
    }
}

struct StructuredWorkout: Codable, Hashable {
    var name: String?
    var description: String?
    var sport: String?
    let elements: [WorkoutElement]

    /// One line per element, e.g. ["Aquec. 2 km", "6× (1000 m @ 4:30–4:45/km + 90 s trote)", "Desaq. 1 km"].
    var lines: [String] {
        elements.compactMap { el in
            if let reps = el.repeat, let steps = el.steps, !steps.isEmpty {
                let inner = steps.map(Self.stepText).joined(separator: " + ")
                return steps.count > 1 ? "\(reps)× (\(inner))" : "\(reps)× \(inner)"
            }
            return el.kind != nil && el.duration != nil ? Self.stepText(el.asStep) : nil
        }
    }

    /// Total metres when every step is distance-based, else nil.
    var distance: Double? {
        var total = 0.0
        for el in elements {
            let isRepeat = el.repeat != nil && !(el.steps ?? []).isEmpty
            let steps = isRepeat ? el.steps! : (el.kind != nil && el.duration != nil ? [el.asStep] : [])
            let times = isRepeat ? el.repeat! : 1
            for (i, s) in steps.enumerated() {
                guard s.duration?.kind == "distance", let m = s.duration?.meters else { return nil }
                // The trailing recovery after the last rep is skipped on the watch.
                let trailingRest = isRepeat && (s.kind == "recovery" || s.kind == "rest") && i == steps.count - 1
                total += m * Double(trailingRest ? times - 1 : times)
            }
        }
        return total > 0 ? total : nil
    }

    static func durationText(_ d: WorkoutDuration?) -> String {
        guard let d else { return "" }
        switch d.kind {
        case "distance":
            let m = d.meters ?? 0
            return m >= 1000 && m.truncatingRemainder(dividingBy: 100) == 0
                ? "\((m / 1000).formatted(.number.locale(Fmt.locale))) km"
                : "\(Int(m)) m"
        case "time":
            let s = Int(d.seconds ?? 0)
            if s >= 60 && s % 60 == 0 { return "\(s / 60) min" }
            return s > 60 ? "\(s / 60)min\(String(format: "%02d", s % 60))" : "\(s) s"
        case "reps":
            return "\(d.reps ?? 0) reps"
        default:
            return "até apertar lap"
        }
    }

    /// The step's pace or heart-rate target, e.g. "4:30–4:45/km", else nil.
    static func targetText(_ s: WorkoutStep) -> String? {
        if let f = s.paceFastSec, let sl = s.paceSlowSec {
            return "\(Fmt.pace(min(f, sl)))–\(Fmt.pace(max(f, sl)))/km"
        }
        if let p = s.paceTargetSec { return "\(Fmt.pace(p))/km" }
        if let lo = s.hrLowBpm, let hi = s.hrHighBpm { return "\(lo)–\(hi) bpm" }
        if let z = s.hrZone { return "Z\(z)" }
        return nil
    }

    private static func stepText(_ s: WorkoutStep) -> String {
        let base = durationText(s.duration) + (targetText(s).map { " @ \($0)" } ?? "")
        switch s.kind {
        case "warmup": return "Aquec. \(base)"
        case "cooldown": return "Desaq. \(base)"
        case "recovery": return "\(base) trote"
        case "rest": return "\(base) parado"
        case "exercise": return "\(base) \(Exercises.label(s.exercise) ?? s.notes ?? "exercício")"
        default: return base
        }
    }
}

/// pt-BR names and how-tos of the strength exercises. Mirrors @run/core/exercises — keep in step.
enum Exercises {
    static let all: [String: (label: String, how: String)] = [
        "push_up": ("Flexão", "Mãos na largura dos ombros, corpo reto da cabeça ao calcanhar; desce o peito até perto do chão e empurra."),
        "knee_push_up": ("Flexão com joelhos", "Flexão com os joelhos no chão; quadril alinhado com tronco, desce o peito e empurra."),
        "incline_push_up": ("Flexão inclinada", "Mãos apoiadas numa superfície alta (sofá, parede, mesa firme); corpo reto, desce o peito e empurra. Mais fácil que a flexão."),
        "wide_push_up": ("Flexão aberta", "Flexão com as mãos bem mais abertas que os ombros; foca mais no peito."),
        "diamond_push_up": ("Flexão diamante", "Flexão com as mãos juntas sob o peito, polegares e indicadores formando um losango; foca no tríceps."),
        "pike_push_up": ("Flexão pike", "Quadril alto formando um V invertido; dobra os cotovelos levando a cabeça em direção ao chão e empurra. Trabalha ombros."),
        "shoulder_tap_push_up": ("Flexão com toque no ombro", "Faz uma flexão e, no alto, toca o ombro oposto com uma mão, depois com a outra, sem girar o quadril."),
        "bench_dip": ("Tríceps na cadeira", "Mãos na borda de uma cadeira atrás de você, pernas à frente; dobra os cotovelos descendo o quadril e sobe."),
        "superman": ("Super-homem", "Deitado de bruços, braços estendidos à frente; eleva braços, peito e pernas do chão ao mesmo tempo, segura 1–2 s e desce."),
        "squat": ("Agachamento", "Pés na largura dos ombros; leva o quadril para trás e para baixo até as coxas ficarem paralelas ao chão, peito alto, e sobe."),
        "sumo_squat": ("Agachamento sumô", "Agachamento com os pés bem afastados e pontas para fora; joelhos acompanham a direção dos pés."),
        "jump_squat": ("Agachamento com salto", "Agacha e sobe explodindo num salto; aterrissa macio já descendo para o próximo."),
        "pistol_squat": ("Agachamento pistol", "Agachamento numa perna só, a outra estendida à frente. Comece segurando num apoio ou descendo até um sofá."),
        "wall_sit": ("Cadeirinha na parede", "Costas apoiadas na parede, desce até os joelhos formarem 90° e segura a posição."),
        "lunge": ("Afundo", "Dá um passo à frente e desce até os dois joelhos formarem 90°, joelho de trás perto do chão; volta e alterna as pernas."),
        "walking_lunge": ("Afundo caminhando", "Afundo andando para frente: a cada passo desce até 90° e já leva a perna de trás para o próximo passo."),
        "side_lunge": ("Afundo lateral", "Dá um passo largo para o lado e senta o quadril sobre essa perna, a outra estendida; volta e alterna."),
        "curtsy_lunge": ("Afundo cruzado", "Leva uma perna para trás cruzando atrás da outra, como uma reverência, e desce; volta e alterna. Trabalha glúteo médio."),
        "jump_lunge": ("Afundo com salto", "Em posição de afundo, salta e troca as pernas no ar, aterrissando no afundo do outro lado."),
        "step_up": ("Subida no degrau", "Sobe num degrau firme com uma perna, empurrando pelo calcanhar até ficar em pé; desce controlado e alterna."),
        "glute_bridge": ("Ponte de glúteo", "Deitado de costas, joelhos dobrados e pés no chão; eleva o quadril até alinhar joelhos, quadril e ombros, aperta o glúteo em cima e desce."),
        "single_leg_glute_bridge": ("Ponte unilateral", "Ponte de glúteo com um pé só no chão e a outra perna estendida no ar; quadril sobe sem torcer."),
        "calf_raise": ("Panturrilha em pé", "Em pé, sobe na ponta dos pés o mais alto que der, segura 1 s e desce devagar. Na borda de um degrau fica mais difícil."),
        "single_leg_calf_raise": ("Panturrilha unilateral", "Elevação de panturrilha em uma perna só, apoiando a mão na parede para equilíbrio; desce devagar."),
        "side_leg_raise": ("Abdução deitado", "Deitado de lado, perna de baixo dobrada; eleva a perna de cima estendida, ponta do pé para frente, e desce devagar."),
        "fire_hydrant": ("Fire hydrant", "De quatro apoios, eleva uma perna dobrada para o lado até a altura do quadril, sem girar o tronco; desce e repete."),
        "plank": ("Prancha", "Antebraços no chão sob os ombros, corpo reto da cabeça aos pés; contrai abdômen e glúteo e segura sem deixar o quadril cair."),
        "side_plank": ("Prancha lateral", "Deitado de lado, apoia o antebraço e a lateral do pé; eleva o quadril formando uma linha reta e segura. Depois o outro lado."),
        "plank_shoulder_tap": ("Prancha com toque no ombro", "Em prancha com braços estendidos, toca o ombro oposto com uma mão de cada vez, sem balançar o quadril."),
        "mountain_climber": ("Escalador", "Em prancha com braços estendidos, leva um joelho ao peito e alterna rápido, como se corresse no lugar."),
        "crunch": ("Abdominal", "Deitado de costas, joelhos dobrados; tira os ombros do chão contraindo o abdômen, sem puxar o pescoço, e desce."),
        "bicycle_crunch": ("Abdominal bicicleta", "Deitado, mãos atrás da cabeça; leva o cotovelo ao joelho oposto enquanto estende a outra perna, alternando como pedalar."),
        "reverse_crunch": ("Abdominal reverso", "Deitado de costas, pernas dobradas no ar; enrola o quadril tirando-o do chão em direção ao peito e desce devagar."),
        "flutter_kicks": ("Tesoura (flutter kick)", "Deitado de costas, lombar colada no chão, pernas estendidas um pouco elevadas; alterna chutes curtos para cima e para baixo."),
        "hollow_rock": ("Hollow rock", "Deitado, braços acima da cabeça e pernas estendidas, tudo levemente elevado em forma de banana; balança para frente e para trás."),
        "sit_up": ("Abdominal completo", "Deitado, joelhos dobrados e pés no chão; sobe o tronco inteiro até sentar e desce controlado."),
        "v_up": ("Canivete (V-up)", "Deitado, braços acima da cabeça; sobe pernas e tronco ao mesmo tempo tentando tocar os pés, formando um V, e desce."),
        "russian_twist": ("Russian twist", "Sentado, tronco inclinado para trás e pés levemente elevados (ou no chão); gira o tronco levando as mãos de um lado ao outro."),
        "leg_raise": ("Elevação de pernas", "Deitado de costas, pernas estendidas; eleva as pernas até a vertical e desce devagar sem encostar no chão, lombar colada."),
        "dead_bug": ("Dead bug", "Deitado, braços para o teto e joelhos a 90° no ar; estende braço e perna opostos até perto do chão, volta e alterna. Lombar colada."),
        "bird_dog": ("Perdigueiro (bird dog)", "De quatro apoios, estende braço e perna opostos até ficarem alinhados com o tronco, segura 1–2 s, volta e alterna."),
        "burpee": ("Burpee", "Agacha, mãos no chão, joga os pés para trás em prancha, faz uma flexão, volta os pés e salta com os braços para cima."),
        "squat_thrust": ("Burpee sem flexão", "Burpee sem flexão e sem salto: agacha, mãos no chão, joga os pés para trás em prancha, volta e levanta."),
        "jumping_jack": ("Polichinelo", "Salta abrindo pernas e levando os braços acima da cabeça; salta de volta fechando."),
        "squat_jack": ("Polichinelo agachado", "Em posição de meio agachamento, salta abrindo e fechando as pernas sem subir o tronco."),
        "star_jump": ("Salto estrela", "Agacha e salta explodindo, abrindo braços e pernas no ar em forma de estrela; aterrissa macio."),
        "skater": ("Patinador", "Salta de lado para uma perna, a outra cruza atrás, como um patinador; alterna de um lado ao outro."),
        "high_knees": ("Skipping alto", "Corre no lugar elevando os joelhos até a altura do quadril, braços acompanhando, rápido."),
        "bear_crawl": ("Caminhada do urso", "De quatro com joelhos um pouco elevados do chão; anda para frente movendo mão e pé opostos, costas retas."),
        "inchworm": ("Inchworm", "Em pé, dobra o tronco e apoia as mãos no chão; anda com as mãos até a prancha, volta andando com as mãos e levanta."),
        "leg_swings": ("Balanço de pernas", "Apoiado numa parede, balança uma perna para frente e para trás de forma solta e crescente; depois de lado a lado. Troca a perna."),
        "arm_circles": ("Círculos de braço", "Braços estendidos para os lados, faz círculos pequenos aumentando aos poucos; depois inverte o sentido."),
        "cat_cow": ("Gato-vaca", "De quatro apoios: arredonda as costas olhando para o umbigo (gato), depois afunda a lombar olhando para frente (vaca). Lento, com a respiração."),
        "hip_flexor_stretch": ("Alongamento flexor do quadril", "Ajoelhado em afundo, joelho de trás no chão; empurra o quadril para frente até sentir a frente do quadril de trás esticar. Troca o lado."),
        "hamstring_stretch": ("Alongamento posterior", "Uma perna estendida à frente com o calcanhar no chão; inclina o tronco à frente com as costas retas até sentir atrás da coxa."),
        "calf_stretch": ("Alongamento panturrilha", "Mãos na parede, uma perna atrás estendida com o calcanhar no chão; inclina para frente até sentir a panturrilha."),
        "pigeon_stretch": ("Pombo (pigeon)", "Uma perna dobrada à frente no chão, canela atravessada, a outra estendida para trás; inclina o tronco sobre a perna da frente. Alonga glúteo."),
    ]

    static func label(_ key: String?) -> String? {
        guard let key else { return nil }
        return all[key]?.label ?? key.replacingOccurrences(of: "_", with: " ")
    }

    static func how(_ key: String?) -> String? {
        key.flatMap { all[$0]?.how }
    }

    /// Exercises with a 3D animation on the site (tools/exercises/build.py).
    static let animated: Set<String> = ["squat", "push_up", "plank", "glute_bridge", "cat_cow", "lunge"]

    /// The site's looping 3D animation of the move, when there is one.
    static func viewerURL(_ key: String) -> URL? {
        animated.contains(key) ? URL(string: "https://run.rfoel.dev/exercicios/\(key)") : nil
    }

    /// A YouTube search for the move, to see it done.
    static func videoURL(_ key: String) -> URL? {
        var c = URLComponents(string: "https://www.youtube.com/results")!
        c.queryItems = [URLQueryItem(name: "search_query", value: "\(label(key) ?? key) exercício como fazer")]
        return c.url
    }
}
