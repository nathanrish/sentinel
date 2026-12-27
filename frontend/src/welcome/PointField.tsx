import { useEffect, useRef } from "react";
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Color,
  PerspectiveCamera,
  Points,
  Scene,
  ShaderMaterial,
  Vector3,
  WebGLRenderer,
} from "three";
import { COLOURS } from "../colours";
import { buildShapes, SCENES, type SceneData } from "./scenes";

const INTRO_MS = 3200;
const LAST = SCENES.length - 1;

interface View {
  colour: string;
  /** How the drawing is tilted and turned, in radians. */
  tilt: number;
  turn: number;
  /** How far away the camera stands. */
  distance: number;
}

const VIEWS: Record<(typeof SCENES)[number], View> = {
  sentinel: { colour: COLOURS.volume, tilt: 0, turn: -0.25, distance: 12 },
  collect: { colour: COLOURS.volume, tilt: 0.95, turn: 0, distance: 12.5 },
  find: { colour: COLOURS.volume, tilt: 0.5, turn: -0.4, distance: 14 },
  connect: { colour: COLOURS.volume, tilt: 0.1, turn: 0.35, distance: 11.5 },
  forecast: { colour: COLOURS.forecast, tilt: 0.06, turn: -0.18, distance: 12 },
  prepare: { colour: COLOURS.scenario, tilt: 0.35, turn: 0.3, distance: 11.5 },
  enter: { colour: COLOURS.volume, tilt: 0, turn: 0, distance: 11 },
};

const VERTEX = `
  attribute vec3 find;
  attribute vec3 connect;
  attribute vec3 forecast;
  attribute vec3 prepare;
  attribute float outside;
  attribute vec4 seed;
  uniform float scene;
  uniform float time;
  uniform float intro;
  uniform float sources;
  uniform float size;
  uniform vec3 colours[${SCENES.length}];
  uniform vec3 mark;
  varying vec3 tint;
  varying float strength;

  // Every source is an arm of the current, and its records drift inwards.
  vec3 collect() {
    float way = fract(seed.x + time * 0.025);
    float arm = floor(seed.y * sources) / sources * 6.2832;
    float reach = mix(6.2, 0.25, pow(way, 0.8));
    float angle = arm + way * 3.6 + (seed.z - 0.5) * 0.5;
    return vec3(cos(angle) * reach, (seed.w - 0.5) * 0.45, sin(angle) * reach);
  }

  vec3 place(int index) {
    if (index == 1) return collect();
    if (index == 2) return find;
    if (index == 3) return connect;
    if (index == 4) return forecast;
    if (index == 5) return prepare;
    return position;
  }

  void main() {
    int from = int(min(floor(scene), ${(LAST - 1).toFixed(1)}));
    float share = scene - float(from);
    // The points do not all leave at once.
    float own = smoothstep(seed.x * 0.4, 0.6 + seed.x * 0.4, share);
    vec3 at = mix(place(from), place(from + 1), own);
    float travel = sin(own * 3.1416);
    at += travel * 1.1 * vec3(
      sin(at.y * 1.3 + seed.y * 6.28), cos(at.z * 1.1 + seed.z * 6.28), sin(at.x * 1.2 + seed.w * 6.28));
    at += 0.035 * vec3(
      sin(time * 0.9 + seed.y * 40.0), cos(time * 0.8 + seed.z * 40.0), sin(time * 0.7 + seed.w * 40.0));

    // They arrive out of the dark, in a turn that slows down.
    float arrived = smoothstep(seed.y * 0.35, 0.65 + seed.y * 0.35, intro);
    float swirl = (1.0 - arrived) * (2.5 + seed.z * 2.0);
    vec3 start = at * (2.2 + seed.w * 3.0) + vec3(0.0, 0.0, 5.0 * (seed.x - 0.7));
    vec3 turned = vec3(
      start.x * cos(swirl) - start.y * sin(swirl), start.x * sin(swirl) + start.y * cos(swirl), start.z);
    at = mix(turned, at, arrived);

    bool marked = outside < -0.5;
    float inForecast = 1.0 - min(abs(scene - 4.0), 1.0);
    vec3 base = mix(colours[from], colours[from + 1], own);
    tint = marked ? mix(mark, base, inForecast) : base;
    tint = mix(tint, vec3(1.0), marked ? 0.12 : seed.z * seed.z * 0.35);

    vec4 view = modelViewMatrix * vec4(at, 1.0);
    gl_Position = projectionMatrix * view;
    float weight = marked ? mix(5.2, 1.0, inForecast) : 0.7 + seed.w * 0.9;
    gl_PointSize = size * weight / max(-view.z, 0.5);
    float depth = clamp((19.0 + view.z) / 11.0, 0.12, 1.0);
    float twinkle = 0.85 + 0.15 * sin(time * 1.6 + seed.x * 60.0);
    float dimmed = 1.0 - 0.72 * inForecast * max(outside, 0.0);
    // The darker colours need more light to look as bright.
    float lift = 1.0 + 0.7 * inForecast + 0.5 * (1.0 - min(abs(scene - 2.0), 1.0)) + 0.45 * (1.0 - min(abs(scene - 5.0), 1.0));
    strength = (marked ? mix(0.9, 0.55, inForecast) : 0.62 * depth * twinkle * lift) * dimmed * (0.15 + 0.85 * arrived);
  }`;

const FRAGMENT = `
  varying vec3 tint;
  varying float strength;
  void main() {
    float d = length(gl_PointCoord - 0.5) * 2.0;
    float glow = smoothstep(0.42, 0.18, d) + pow(max(0.0, 1.0 - d), 2.2) * 0.55;
    if (glow < 0.01) discard;
    gl_FragColor = vec4(tint, glow * strength);
    #include <colorspace_fragment>
  }`;

function buildPoints(count: number, data: SceneData) {
  const shapes = buildShapes(count, data);
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(shapes.sentinel, 3));
  for (const name of ["find", "connect", "forecast", "prepare"] as const) {
    geometry.setAttribute(name, new BufferAttribute(shapes[name], 3));
  }
  // The points of exploited CVEs are told apart by a value that no other point has.
  shapes.outside.fill(-1, 0, shapes.marked);
  geometry.setAttribute("outside", new BufferAttribute(shapes.outside, 1));
  geometry.setAttribute("seed", new BufferAttribute(shapes.seeds, 4));
  return geometry;
}

interface Props {
  data: SceneData;
  /** Nothing moves by itself. Scrolling still changes the scene. */
  paused: boolean;
  /** The visitor asked for less motion: scenes change at once. */
  still: boolean;
  /** Which scene the visitor has scrolled to, with the way to the next one as a fraction. */
  readScene: () => number;
  onUnavailable: () => void;
}

/** Thousands of points that take one shape after the other. It repeats what the text says. */
export default function PointField({ data, paused, still, readScene, onUnavailable }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const state = useRef({ paused, still, readScene, wake: () => {} });
  state.current.paused = paused;
  state.current.still = still;
  state.current.readScene = readScene;
  const field = useRef<{ points: Points; material: ShaderMaterial } | null>(null);
  const firstData = useRef(data);

  useEffect(() => {
    const container = frame.current;
    if (!container) {
      return;
    }
    let renderer: WebGLRenderer;
    try {
      renderer = new WebGLRenderer({ alpha: true, powerPreference: "high-performance" });
    } catch {
      onUnavailable();
      return;
    }
    const current = state.current;
    const canvas = renderer.domElement;
    canvas.className = "block size-full";
    container.append(canvas);
    const material = new ShaderMaterial({
      transparent: true,
      depthWrite: false,
      depthTest: false,
      blending: AdditiveBlending,
      vertexShader: VERTEX,
      fragmentShader: FRAGMENT,
      uniforms: {
        scene: { value: 0 },
        time: { value: 0 },
        intro: { value: current.still ? 1 : 0 },
        sources: { value: firstData.current.sources },
        size: { value: 1 },
        colours: { value: SCENES.map((name) => new Color(VIEWS[name].colour)) },
        mark: { value: new Color(COLOURS.exploited) },
      },
    });
    const uniforms = material.uniforms as Record<string, { value: number }>;
    const set = (name: string, value: number) => {
      const uniform = uniforms[name];
      if (uniform) {
        uniform.value = value;
      }
    };
    const count = container.clientWidth < 640 ? 7000 : 14_000;
    const points = new Points(buildPoints(count, firstData.current), material);
    points.frustumCulled = false;
    field.current = { points, material };
    const scene = new Scene();
    scene.add(points);
    const camera = new PerspectiveCamera(40, 1, 0.1, 60);
    const pointer = { x: 0, y: 0, atX: 0, atY: 0 };
    let shown = current.still ? Math.round(current.readScene()) : current.readScene();
    let [time, before, pending] = [0, 0, 0];
    let intro = current.still ? 1 : 0;

    const between = (at: number, read: (view: View) => number) => {
      const from = Math.min(Math.floor(at), LAST - 1);
      const share = at - from;
      const eased = share * share * (3 - 2 * share);
      const [a, b] = [SCENES[from], SCENES[from + 1]];
      return a && b ? read(VIEWS[a]) * (1 - eased) + read(VIEWS[b]) * eased : 0;
    };

    function draw(now: number) {
      pending = 0;
      // After a pause in another tab the time goes on where it was.
      const passed = before === 0 ? 0 : Math.min(now - before, 50);
      before = now;
      const sought = current.still ? Math.round(current.readScene()) : current.readScene();
      shown = current.still ? sought : shown + (sought - shown) * (1 - Math.exp(-passed / 140));
      if (Math.abs(sought - shown) < 0.0005) {
        shown = sought;
      }
      if (!current.paused) {
        time += passed / 1000;
      }
      intro = Math.min(intro + passed / INTRO_MS, 1);
      set("scene", shown);
      set("time", time);
      set("intro", intro);

      const narrow = camera.aspect < 1;
      // On the last scene the drawing moves to the middle, above the way in.
      const last = Math.max(shown - (LAST - 1), 0);
      points.position.set(narrow ? 0 : 3.1 * (1 - last), narrow ? 1.95 : 0.1 + 1.25 * last, 0);
      points.scale.setScalar(narrow ? 0.47 - 0.07 * last : 1 - 0.38 * last);
      points.rotation.set(
        between(shown, (view) => view.tilt) + pointer.atY * 0.06,
        between(shown, (view) => view.turn) + Math.sin(time * 0.16) * 0.16 + pointer.atX * 0.12,
        0,
      );
      pointer.atX += (pointer.x - pointer.atX) * 0.05;
      pointer.atY += (pointer.y - pointer.atY) * 0.05;
      camera.position.set(0, 0, between(shown, (view) => view.distance) + 5 * (1 - intro) ** 3);
      camera.lookAt(new Vector3(0, 0, 0));
      renderer.render(scene, camera);
      if (!current.paused || shown !== sought || intro < 1) {
        wake();
      } else {
        before = 0;
      }
    }
    function wake() {
      if (pending === 0) {
        pending = requestAnimationFrame(draw);
      }
    }
    current.wake = wake;

    const resize = new ResizeObserver(() => {
      const { clientWidth: width, clientHeight: height } = container;
      if (width === 0 || height === 0) {
        return;
      }
      const ratio = Math.min(window.devicePixelRatio, 1.75);
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height, false);
      set("size", ratio * Math.max(height, 640) * 0.058);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      wake();
    });
    resize.observe(container);
    function follow(event: PointerEvent) {
      if (event.pointerType === "mouse" && !current.paused) {
        pointer.x = event.clientX / window.innerWidth - 0.5;
        pointer.y = event.clientY / window.innerHeight - 0.5;
      }
    }
    window.addEventListener("scroll", wake, { passive: true });
    window.addEventListener("pointermove", follow, { passive: true });
    canvas.addEventListener("webglcontextlost", onUnavailable);

    return () => {
      canvas.removeEventListener("webglcontextlost", onUnavailable);
      window.removeEventListener("scroll", wake);
      window.removeEventListener("pointermove", follow);
      cancelAnimationFrame(pending);
      pending = -1;
      resize.disconnect();
      points.geometry.dispose();
      material.dispose();
      renderer.dispose();
      canvas.remove();
      field.current = null;
    };
  }, [onUnavailable]);

  // The first shapes need no data, so the page opens at once. The rest follows when it arrives.
  useEffect(() => {
    const drawn = field.current;
    if (!drawn || data === firstData.current) {
      return;
    }
    firstData.current = data;
    const count = drawn.points.geometry.getAttribute("position").count;
    drawn.points.geometry.dispose();
    drawn.points.geometry = buildPoints(count, data);
    (drawn.material.uniforms.sources as { value: number }).value = data.sources;
    state.current.wake();
  }, [data]);

  // biome-ignore lint/correctness/useExhaustiveDependencies: motion goes on when the pause ends
  useEffect(() => state.current.wake(), [paused]);

  return <div ref={frame} aria-hidden="true" data-testid="point-field" className="size-full" />;
}
