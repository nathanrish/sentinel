import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import {
  AdditiveBlending,
  BufferAttribute,
  BufferGeometry,
  Color,
  DoubleSide,
  Fog,
  Group,
  LineBasicMaterial,
  LineSegments,
  Mesh,
  MeshBasicMaterial,
  PerspectiveCamera,
  Points,
  Raycaster,
  Scene,
  ShaderMaterial,
  Vector2,
  Vector3,
  WebGLRenderer,
} from "three";
import { COLOURS, volumeRgb } from "../../colours";
import { formatMonth } from "../../format";
import { bandLabel, type LandscapeModel } from "../../overview/data";
import { type LandscapeHit, LandscapeTooltip } from "./LandscapeTooltip";
import { Tooltip } from "./Tooltip";

const WIDTH = 19;
const DEPTH = 9;
const HEIGHT = 3.6;
/** Points drawn between two values, for a smooth surface. It still passes through every value. */
const STEPS = 5;
const RISE_MS = 1500;
const TURN_MS = 4500;
const TURN = 0.3;
const BEACON_HEIGHT = 0.55;
const HIT_RADIUS = 14;

interface Label {
  text: string;
  position: Vector3;
}

const smooth = (share: number) => share * share * (3 - 2 * share);

/** The surface in units of the highest value, between the counts of whole weeks and bands. */
function heightAt({ weeks, highest }: LandscapeModel, week: number, band: number): number {
  const [w, b] = [Math.floor(week), Math.floor(band)];
  const [u, v] = [smooth(week - w), smooth(band - b)];
  const count = (dw: number, db: number) =>
    weeks[Math.min(w + dw, weeks.length - 1)]?.scored[Math.min(b + db, 19)] ?? 0;
  const near = count(0, 0) * (1 - u) + count(1, 0) * u;
  const far = count(0, 1) * (1 - u) + count(1, 1) * u;
  return (near * (1 - v) + far * v) / highest;
}

function buildScene(model: LandscapeModel) {
  const columns = model.weeks.length;
  const bands = 20;
  const x = (week: number) => (week / (columns - 1) - 0.5) * WIDTH;
  // The most severe scores stand in front, where the exploited CVEs would otherwise be hidden.
  const z = (band: number) => (band / (bands - 1) - 0.5) * DEPTH;
  const y = (share: number) => share * HEIGHT;
  const world = new Group();

  const across = (columns - 1) * STEPS + 1;
  const along = (bands - 1) * STEPS + 1;
  const positions = new Float32Array(across * along * 3);
  const colours = new Float32Array(across * along * 3);
  const colour = new Color();
  for (let i = 0; i < across; i++) {
    for (let j = 0; j < along; j++) {
      const share = heightAt(model, i / STEPS, j / STEPS);
      const at = (i * along + j) * 3;
      positions.set([x(i / STEPS), y(share), z(j / STEPS)], at);
      const [r, g, b] = volumeRgb(share ** 0.6);
      colour.setRGB(r / 255, g / 255, b / 255, "srgb");
      colours.set([colour.r, colour.g, colour.b], at);
    }
  }
  const position = new BufferAttribute(positions, 3);
  const vertexColour = new BufferAttribute(colours, 3);

  const faces: number[] = [];
  const lines: number[] = [];
  for (let i = 0; i < across; i++) {
    for (let j = 0; j < along; j++) {
      const at = i * along + j;
      if (i < across - 1 && j < along - 1) {
        faces.push(at, at + 1, at + along, at + 1, at + along + 1, at + along);
      }
      if (i < across - 1 && j % STEPS === 0) {
        lines.push(at, at + along);
      }
      if (j < along - 1 && i % STEPS === 0) {
        lines.push(at, at + 1);
      }
    }
  }
  const surface = new BufferGeometry();
  surface.setAttribute("position", position);
  surface.setAttribute("color", vertexColour);
  surface.setIndex(faces);
  const mesh = new Mesh(
    surface,
    new MeshBasicMaterial({
      vertexColors: true,
      side: DoubleSide,
      transparent: true,
      opacity: 0.5,
      polygonOffset: true,
      polygonOffsetFactor: 1,
      polygonOffsetUnits: 1,
    }),
  );
  world.add(mesh);

  const grid = new BufferGeometry();
  grid.setAttribute("position", position);
  grid.setAttribute("color", vertexColour);
  grid.setIndex(lines);
  world.add(
    new LineSegments(
      grid,
      new LineBasicMaterial({
        vertexColors: true,
        transparent: true,
        opacity: 0.9,
        blending: AdditiveBlending,
        depthWrite: false,
      }),
    ),
  );

  const stems: number[] = [];
  const heads: number[] = [];
  const beacons = model.beacons.map(({ item, week }) => {
    const band = Math.min((item.cvss_score ?? 0) * 2, 19.9) - 0.5;
    const ground = y(heightAt(model, week, Math.max(band, 0)));
    const head = new Vector3(x(week), ground + BEACON_HEIGHT, z(Math.min(Math.max(band, 0), 19)));
    stems.push(head.x, ground, head.z, head.x, head.y, head.z);
    heads.push(head.x, head.y, head.z);
    return { item, head };
  });
  const stemGeometry = new BufferGeometry();
  stemGeometry.setAttribute("position", new BufferAttribute(new Float32Array(stems), 3));
  world.add(
    new LineSegments(
      stemGeometry,
      new LineBasicMaterial({ color: COLOURS.exploited, transparent: true, opacity: 0.55 }),
    ),
  );
  const headGeometry = new BufferGeometry();
  headGeometry.setAttribute("position", new BufferAttribute(new Float32Array(heads), 3));
  const glow = new ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: AdditiveBlending,
    uniforms: { colour: { value: new Color(COLOURS.exploited) }, scale: { value: 1 } },
    vertexShader: `
      uniform float scale;
      void main() {
        vec4 view = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = scale * 210.0 / -view.z;
        gl_Position = projectionMatrix * view;
      }`,
    fragmentShader: `
      uniform vec3 colour;
      void main() {
        float d = length(gl_PointCoord - 0.5) * 2.0;
        float core = smoothstep(0.34, 0.24, d);
        float halo = pow(max(0.0, 1.0 - d), 2.5) * 0.7;
        gl_FragColor = vec4(mix(colour, vec3(1.0), core * 0.45), core + halo);
        #include <colorspace_fragment>
      }`,
  });
  world.add(new Points(headGeometry, glow));

  const labels: Label[] = [];
  let month = "";
  model.weeks.forEach(({ week_start }, week) => {
    const next = formatMonth(week_start);
    // A label for every second month leaves room on narrow screens.
    if (next !== month && week > 0 && new Date(week_start).getUTCMonth() % 2 === 0) {
      labels.push({ text: next, position: new Vector3(x(week), 0, DEPTH / 2 + 0.7) });
    }
    month = next;
  });
  for (const score of [2, 4, 6, 8, 10]) {
    labels.push({
      text: score === 10 ? "CVSS 10" : String(score),
      position: new Vector3(-WIDTH / 2 - 0.55, 0, z(Math.min(score * 2, 19))),
    });
  }
  return { world, mesh, beacons, labels, glow, across, along };
}

interface Props {
  model: LandscapeModel;
  onUnavailable: () => void;
}

/** The surface is drawn on a canvas. The flat map and the table hold the same data for everyone. */
export default function Landscape3d({ model, onUnavailable }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const labelLayer = useRef<HTMLDivElement>(null);
  const [hit, setHit] = useState<{ x: number; y: number; width: number; hit: LandscapeHit }>();
  const navigate = useNavigate();
  const open = useRef(navigate);
  open.current = navigate;

  useEffect(() => {
    const container = frame.current;
    const layer = labelLayer.current;
    if (!container || !layer) {
      return;
    }
    let renderer: WebGLRenderer;
    try {
      renderer = new WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      onUnavailable();
      return;
    }
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const { world, mesh, beacons, labels, glow, across, along } = buildScene(model);
    const scene = new Scene();
    scene.fog = new Fog(COLOURS.canvas, 18, 40);
    scene.add(world);
    const camera = new PerspectiveCamera(33, 1, 0.1, 100);
    const canvas = renderer.domElement;
    canvas.className = "block size-full touch-pan-y cursor-grab active:cursor-grabbing";
    canvas.setAttribute("role", "img");
    canvas.setAttribute(
      "aria-label",
      "Surface of CVEs published by week and CVSS score, with a marker on each exploited CVE. The flat map and the table hold the same data.",
    );
    container.prepend(canvas);

    const texts = labels.map(({ text }) => {
      const element = document.createElement("span");
      element.textContent = text;
      element.className = "absolute left-0 top-0 whitespace-nowrap text-xs text-muted";
      layer.append(element);
      return element;
    });

    let [width, height] = [1, 1];
    // On a narrow frame the surface runs away from the viewer, so that it fills the height.
    let [yaw, pitch] = container.clientWidth < 640 ? [-0.95, 0.55] : [-0.3, 0.44];
    let drag: { x: number; y: number; moved: boolean } | null = null;
    let touched = still;
    let visible = true;
    let pending = 0;
    const started = performance.now();
    const projected = new Vector3();

    function toScreen(point: Vector3) {
      projected.copy(point);
      world.localToWorld(projected).project(camera);
      return { x: ((projected.x + 1) / 2) * width, y: ((1 - projected.y) / 2) * height };
    }

    function draw(now: number) {
      pending = 0;
      const rise = still ? 1 : Math.min((now - started) / RISE_MS, 1);
      world.scale.y = Math.max(1 - (1 - rise) ** 3, 0.001);
      const turn = Math.min((now - started) / TURN_MS, 1);
      const drift = touched ? 0 : TURN * (1 - turn) ** 3;
      // A narrow frame needs more distance to hold the whole width.
      const distance = 19.6 * Math.max(1, 1.9 / camera.aspect) ** 0.8;
      const angle = yaw + drift;
      camera.position.set(
        Math.sin(angle) * Math.cos(pitch) * distance,
        Math.sin(pitch) * distance,
        Math.cos(angle) * Math.cos(pitch) * distance,
      );
      camera.lookAt(0, 0.35, 0);
      camera.updateMatrixWorld();
      world.updateMatrixWorld();
      renderer.render(scene, camera);
      labels.forEach(({ position }, index) => {
        const { x, y } = toScreen(position);
        const text = texts[index];
        if (text) {
          text.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
        }
      });
      if (visible && (rise < 1 || (!touched && turn < 1))) {
        request();
      }
    }

    function request() {
      if (pending === 0) {
        pending = requestAnimationFrame(draw);
      }
    }

    const resize = new ResizeObserver(() => {
      width = container.clientWidth;
      height = container.clientHeight;
      const ratio = Math.min(window.devicePixelRatio, 2);
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height, false);
      (glow.uniforms.scale as { value: number }).value = (ratio * height) / 460;
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      request();
    });
    resize.observe(container);
    const watch = new IntersectionObserver(([entry]) => {
      visible = entry?.isIntersecting ?? true;
      if (visible) {
        request();
      }
    });
    watch.observe(container);

    const raycaster = new Raycaster();
    function find(x: number, y: number): LandscapeHit | null {
      let nearest: { item: (typeof beacons)[number]["item"]; distance: number } | null = null;
      for (const { item, head } of beacons) {
        const at = toScreen(head);
        const distance = Math.hypot(at.x - x, at.y - y);
        if (distance < HIT_RADIUS && distance < (nearest?.distance ?? Number.POSITIVE_INFINITY)) {
          nearest = { item, distance };
        }
      }
      if (nearest) {
        return { kind: "exploited", item: nearest.item };
      }
      raycaster.setFromCamera(new Vector2((x / width) * 2 - 1, 1 - (y / height) * 2), camera);
      const [first] = raycaster.intersectObject(mesh);
      if (first?.face) {
        const week = Math.round(Math.floor(first.face.a / along) / STEPS);
        const band = Math.round((first.face.a % along) / STEPS);
        const data = model.weeks[Math.min(week, (across - 1) / STEPS)];
        return data
          ? { kind: "cell", week: data, band: bandLabel(band), count: data.scored[band] ?? 0 }
          : null;
      }
      return null;
    }

    function point(event: PointerEvent) {
      const box = canvas.getBoundingClientRect();
      return { x: event.clientX - box.left, y: event.clientY - box.top };
    }
    function down(event: PointerEvent) {
      drag = { ...point(event), moved: false };
      canvas.setPointerCapture(event.pointerId);
    }
    function move(event: PointerEvent) {
      const at = point(event);
      if (drag) {
        const [dx, dy] = [at.x - drag.x, at.y - drag.y];
        if (drag.moved || Math.hypot(dx, dy) > 4) {
          if (!touched) {
            // Continue from the angle that the drift had reached.
            yaw = Math.atan2(camera.position.x, camera.position.z);
            touched = true;
          }
          yaw = Math.min(Math.max(yaw - dx * 0.005, -1.2), 1.2);
          pitch = Math.min(Math.max(pitch + dy * 0.004, 0.15), 1.35);
          drag = { ...at, moved: true };
          setHit(undefined);
          request();
        }
        return;
      }
      const found = find(at.x, at.y);
      canvas.style.cursor = found?.kind === "exploited" ? "pointer" : "";
      setHit(found ? { ...at, width, hit: found } : undefined);
    }
    function up(event: PointerEvent) {
      if (drag && !drag.moved) {
        const at = point(event);
        const found = find(at.x, at.y);
        // A first tap has no hover before it, so it only shows the label.
        if (found?.kind === "exploited" && event.pointerType === "mouse") {
          open.current(`/vulnerabilities/${found.item.cve_id}`);
        } else {
          setHit(found ? { ...at, width, hit: found } : undefined);
        }
      }
      drag = null;
    }
    function leave() {
      setHit(undefined);
    }
    function cancel() {
      drag = null;
    }
    canvas.addEventListener("pointerdown", down);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", cancel);
    canvas.addEventListener("pointerleave", leave);
    canvas.addEventListener("webglcontextlost", onUnavailable);

    return () => {
      canvas.removeEventListener("webglcontextlost", onUnavailable);
      cancelAnimationFrame(pending);
      pending = -1;
      resize.disconnect();
      watch.disconnect();
      world.traverse((object) => {
        if (object instanceof Mesh || object instanceof LineSegments || object instanceof Points) {
          object.geometry.dispose();
          object.material.dispose();
        }
      });
      renderer.dispose();
      canvas.remove();
      layer.replaceChildren();
    };
  }, [model, onUnavailable]);

  return (
    <div ref={frame} className="relative size-full overflow-hidden">
      <div ref={labelLayer} aria-hidden="true" className="pointer-events-none absolute inset-0" />
      {hit && (
        <Tooltip x={hit.x} y={hit.y} within={hit.width}>
          <LandscapeTooltip hit={hit.hit} />
        </Tooltip>
      )}
    </div>
  );
}
