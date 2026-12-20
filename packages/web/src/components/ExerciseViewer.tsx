import {
  ArrowCounterClockwiseIcon,
  ArrowLeftIcon,
  PauseIcon,
  PlayIcon,
  WarningIcon,
} from "@phosphor-icons/react";
import { exercise } from "@run/core/exercises";
import { cn } from "cn";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { clone as cloneSkinned } from "three/examples/jsm/utils/SkeletonUtils.js";
import { Button } from "@/components/ui/button";

// One exercise as a looping 3D animation: a grey mannequin on white, the camera
// turned with a finger or the mouse, the pace adjustable. The model and every
// clip live in /exercises/ybot.glb (built by tools/exercises/build.py).

const MODEL_URL = "/exercises/ybot.glb";
const SPEEDS = [0.5, 1, 1.5, 2] as const;
// Camera direction from the subject: front-right, a little above.
const VIEW_DIR = new THREE.Vector3(0.62, 0.42, 0.78).normalize();

// The GLB is shared by every exercise page; load it once per session.
let gltfPromise: Promise<{ scene: THREE.Group; animations: THREE.AnimationClip[] }> | null = null;
function loadModel() {
  gltfPromise ??= new GLTFLoader().loadAsync(MODEL_URL);
  return gltfPromise;
}

export default function ExerciseViewer({
  exerciseKey,
  onBack,
}: {
  exerciseKey: string;
  /** Absent when embedded (the iPhone app's sheet has its own title bar). */
  onBack?: () => void;
}) {
  const ex = exercise(exerciseKey);
  const mount = useRef<HTMLDivElement>(null);
  const action = useRef<THREE.AnimationAction | null>(null);
  const controls = useRef<OrbitControls | null>(null);
  const camera = useRef<THREE.PerspectiveCamera | null>(null);
  const home = useRef({ pos: new THREE.Vector3(2.3, 1.5, 2.9), target: new THREE.Vector3(0, 0.65, 0) });
  const [speed, setSpeed] = useState<number>(1);
  const [playing, setPlaying] = useState(true);
  const [state, setState] = useState<"loading" | "ready" | "missing" | "error">("loading");

  useEffect(() => {
    const el = mount.current;
    if (!el) return;
    let disposed = false;

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.setClearColor(0xffffff);
    renderer.domElement.style.display = "block";
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(35, 1, 0.05, 50);
    cam.position.copy(home.current.pos);
    camera.current = cam;

    scene.add(new THREE.HemisphereLight(0xffffff, 0xd8d8dc, 1.6));
    const sun = new THREE.DirectionalLight(0xffffff, 1.8);
    sun.position.set(2, 4, 3);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = -2;
    sun.shadow.camera.right = 2;
    sun.shadow.camera.top = 2;
    sun.shadow.camera.bottom = -2;
    sun.shadow.radius = 6;
    scene.add(sun);

    // A floor that only shows the shadow, so the page stays white.
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(20, 20),
      new THREE.ShadowMaterial({ opacity: 0.12 }),
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);
    const grid = new THREE.GridHelper(4, 8, 0xe4e4e8, 0xeeeef1);
    scene.add(grid);

    const orbit = new OrbitControls(cam, renderer.domElement);
    orbit.target.copy(home.current.target);
    orbit.enableDamping = true;
    orbit.enablePan = false;
    orbit.minDistance = 1.2;
    orbit.maxDistance = 8;
    orbit.maxPolarAngle = Math.PI / 2 - 0.02; // never under the floor
    orbit.update();
    controls.current = orbit;

    const clock = new THREE.Clock();
    let mixer: THREE.AnimationMixer | null = null;

    loadModel()
      .then((gltf) => {
        if (disposed) return;
        const clip = gltf.animations.find((a) => a.name === exerciseKey);
        if (!clip) {
          setState("missing");
          return;
        }
        // Each page gets its own copy so mixers don't fight over one skeleton.
        const model = cloneSkinned(gltf.scene);
        const body = new THREE.MeshStandardMaterial({ color: 0xa3a3a8, roughness: 0.55 });
        const joints = new THREE.MeshStandardMaterial({ color: 0x6b6b72, roughness: 0.5 });
        const prop = new THREE.MeshStandardMaterial({ color: 0xdcdce0, roughness: 0.8 });
        model.traverse((o) => {
          // Benches, steps and walls: only the ones this exercise uses.
          if (o.name.startsWith("prop_")) {
            o.visible = o.name.startsWith(`prop_${exerciseKey}_`);
            if ((o as THREE.Mesh).isMesh) {
              (o as THREE.Mesh).material = prop;
              o.castShadow = o.receiveShadow = true;
            }
            return;
          }
          if ((o as THREE.Mesh).isMesh) {
            const m = o as THREE.Mesh;
            m.material = m.name.includes("Joints") ? joints : body;
            m.castShadow = true;
            m.frustumCulled = false;
          }
        });
        scene.add(model);
        mixer = new THREE.AnimationMixer(model);
        const a = mixer.clipAction(clip);
        a.play();
        action.current = a;
        frame(model, mixer, clip);
        setState("ready");
      })
      .catch(() => !disposed && setState("error"));

    // Fit the camera to everything the body sweeps through in the clip, so a
    // squat and a plank both fill the view.
    const frame = (model: THREE.Object3D, m: THREE.AnimationMixer, clip: THREE.AnimationClip) => {
      const box = new THREE.Box3();
      for (let i = 0; i < 8; i++) {
        m.setTime((clip.duration * i) / 8);
        model.updateMatrixWorld(true);
        // Only what's shown: the other exercises' props are hidden.
        model.traverse((o) => {
          if ((o as THREE.Mesh).isMesh && o.visible) box.expandByObject(o, true);
        });
      }
      m.setTime(0);
      const sphere = box.getBoundingSphere(new THREE.Sphere());
      const vfov = THREE.MathUtils.degToRad(cam.fov);
      const hfov = 2 * Math.atan(Math.tan(vfov / 2) * cam.aspect);
      const dist = (sphere.radius * 1.05) / Math.sin(Math.min(vfov, hfov) / 2);
      // Aim a bit low so the body sits above the controls at the bottom.
      const target = sphere.center.clone().add(new THREE.Vector3(0, -sphere.radius * 0.12, 0));
      home.current = { pos: target.clone().addScaledVector(VIEW_DIR, dist), target };
      cam.position.copy(home.current.pos);
      orbit.target.copy(target);
      orbit.update();
    };

    const resize = () => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      renderer.setSize(w, h, false);
      cam.aspect = w / h;
      cam.updateProjectionMatrix();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    resize();

    renderer.setAnimationLoop(() => {
      const dt = clock.getDelta();
      mixer?.update(dt);
      orbit.update();
      renderer.render(scene, cam);
    });

    return () => {
      disposed = true;
      ro.disconnect();
      renderer.setAnimationLoop(null);
      orbit.dispose();
      renderer.dispose();
      el.removeChild(renderer.domElement);
      action.current = null;
    };
  }, [exerciseKey]);

  useEffect(() => {
    const a = action.current;
    if (!a) return;
    a.timeScale = speed;
    a.paused = !playing;
  }, [speed, playing, state]);

  const resetCamera = () => {
    camera.current?.position.copy(home.current.pos);
    controls.current?.target.copy(home.current.target);
    controls.current?.update();
  };

  return (
    <section className="flex flex-col gap-6">
      {ex && <title>{`${ex.label} · run`}</title>}
      {onBack && (
        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon-lg"
            onClick={onBack}
            aria-label="voltar"
            title="voltar"
            className="-ml-2"
          >
            <ArrowLeftIcon className="size-5" />
          </Button>
          <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">
            {ex?.label ?? exerciseKey}
          </h1>
        </div>
      )}

      <div className="relative overflow-hidden rounded-2xl bg-white">
        <div
          ref={mount}
          className="h-[62vh] min-h-80 w-full touch-none select-none md:h-[68vh]"
        />
        {state !== "ready" && (
          <div className="absolute inset-0 flex items-center justify-center p-6 text-center text-sm text-neutral-500">
            {state === "loading" ? (
              "Carregando…"
            ) : (
              <span className="flex items-center gap-2">
                <WarningIcon className="size-4 shrink-0" />
                {state === "missing"
                  ? "Ainda não tem animação 3D deste exercício."
                  : "Não carregou o modelo 3D."}
              </span>
            )}
          </div>
        )}
        <div className="absolute inset-x-0 bottom-0 flex flex-wrap items-center justify-between gap-2 p-3">
          <div className="flex gap-1 rounded-full bg-neutral-900/5 p-1">
            {SPEEDS.map((s) => (
              <button
                key={s}
                onClick={() => setSpeed(s)}
                className={cn(
                  "h-8 min-w-11 rounded-full px-2.5 text-sm font-semibold tabular-nums text-neutral-600 transition-colors",
                  speed === s && "bg-white text-neutral-950 shadow-sm",
                )}
              >
                {s.toLocaleString("pt-BR")}×
              </button>
            ))}
          </div>
          <div className="flex gap-1">
            <button
              onClick={() => setPlaying((p) => !p)}
              aria-label={playing ? "pausar" : "continuar"}
              className="flex size-10 items-center justify-center rounded-full bg-neutral-900/5 text-neutral-800"
            >
              {playing ? <PauseIcon weight="fill" className="size-5" /> : <PlayIcon weight="fill" className="size-5" />}
            </button>
            <button
              onClick={resetCamera}
              aria-label="voltar a câmera"
              title="voltar a câmera"
              className="flex size-10 items-center justify-center rounded-full bg-neutral-900/5 text-neutral-800"
            >
              <ArrowCounterClockwiseIcon className="size-5" />
            </button>
          </div>
        </div>
      </div>

      {ex && (
        <p className="rounded-2xl bg-card p-5 leading-relaxed sm:p-6">{ex.how}</p>
      )}
      <p className="-mt-3 text-xs text-muted-foreground">
        Arraste para girar, pinça ou roda do mouse para aproximar.
      </p>
    </section>
  );
}
