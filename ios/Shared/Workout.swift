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

/// pt-BR names of the strength exercises. Mirrors @run/core/exercises — keep in step.
enum Exercises {
    static let labels: [String: String] = [
        "push_up": "Flexão",
        "knee_push_up": "Flexão com joelhos",
        "incline_push_up": "Flexão inclinada",
        "wide_push_up": "Flexão aberta",
        "diamond_push_up": "Flexão diamante",
        "pike_push_up": "Flexão pike",
        "shoulder_tap_push_up": "Flexão com toque no ombro",
        "bench_dip": "Tríceps na cadeira",
        "superman": "Super-homem",
        "squat": "Agachamento",
        "sumo_squat": "Agachamento sumô",
        "jump_squat": "Agachamento com salto",
        "pistol_squat": "Agachamento pistol",
        "wall_sit": "Cadeirinha na parede",
        "lunge": "Afundo",
        "walking_lunge": "Afundo caminhando",
        "side_lunge": "Afundo lateral",
        "curtsy_lunge": "Afundo cruzado",
        "jump_lunge": "Afundo com salto",
        "step_up": "Subida no degrau",
        "glute_bridge": "Ponte de glúteo",
        "single_leg_glute_bridge": "Ponte unilateral",
        "calf_raise": "Panturrilha em pé",
        "single_leg_calf_raise": "Panturrilha unilateral",
        "side_leg_raise": "Abdução deitado",
        "fire_hydrant": "Fire hydrant",
        "plank": "Prancha",
        "side_plank": "Prancha lateral",
        "plank_shoulder_tap": "Prancha com toque no ombro",
        "mountain_climber": "Escalador",
        "crunch": "Abdominal",
        "bicycle_crunch": "Abdominal bicicleta",
        "reverse_crunch": "Abdominal reverso",
        "flutter_kicks": "Tesoura (flutter kick)",
        "hollow_rock": "Hollow rock",
        "sit_up": "Abdominal completo",
        "v_up": "Canivete (V-up)",
        "russian_twist": "Russian twist",
        "leg_raise": "Elevação de pernas",
        "dead_bug": "Dead bug",
        "bird_dog": "Perdigueiro (bird dog)",
        "burpee": "Burpee",
        "squat_thrust": "Burpee sem flexão",
        "jumping_jack": "Polichinelo",
        "squat_jack": "Polichinelo agachado",
        "star_jump": "Salto estrela",
        "skater": "Patinador",
        "high_knees": "Skipping alto",
        "bear_crawl": "Caminhada do urso",
        "inchworm": "Inchworm",
        "leg_swings": "Balanço de pernas",
        "arm_circles": "Círculos de braço",
        "cat_cow": "Gato-vaca",
        "hip_flexor_stretch": "Alongamento flexor do quadril",
        "hamstring_stretch": "Alongamento posterior",
        "calf_stretch": "Alongamento panturrilha",
        "pigeon_stretch": "Pombo (pigeon)",
    ]

    static func label(_ key: String?) -> String? {
        guard let key else { return nil }
        return labels[key] ?? key.replacingOccurrences(of: "_", with: " ")
    }
}
