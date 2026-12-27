import type { LandscapeModel } from "../overview/data";

/** What the points show, in the order in which a visitor scrolls past them. */
export const SCENES = [
  "sentinel",
  "collect",
  "find",
  "connect",
  "forecast",
  "prepare",
  "enter",
] as const;

export interface SceneData {
  /** How many sources flow in. */
  sources: number;
  /** The share of all CVEs that are known to be exploited. */
  exploited: number;
  landscape: LandscapeModel | null;
  /** The probability of each number of additions, and the range that is forecast. */
  forecast: { distribution: number[]; lower: number; upper: number } | null;
}

/** The place of every point in the scenes that do not flow, three numbers for each point. */
export interface Shapes {
  /** The first points stand for exploited CVEs. */
  marked: number;
  sentinel: Float32Array;
  find: Float32Array;
  connect: Float32Array;
  forecast: Float32Array;
  prepare: Float32Array;
  /** 1 for a point that stays in the background of the forecast. */
  outside: Float32Array;
  /** Four random numbers for each point, which make it move in its own way. */
  seeds: Float32Array;
}

type Random = () => number;
type Place = [number, number, number];

/** The same drawing on every visit. */
function randomFrom(seed: number): Random {
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
  };
}

const bell = (random: Random) => (random() + random() + random() - 1.5) / 1.5;

/** Evenly spread directions. */
function direction(random: Random): Place {
  const height = random() * 2 - 1;
  const angle = random() * Math.PI * 2;
  const radius = Math.sqrt(1 - height * height);
  return [Math.cos(angle) * radius, height, Math.sin(angle) * radius];
}

const ball = (random: Random, radius: number, around: Place = [0, 0, 0]): Place => {
  const reach = radius * Math.cbrt(random());
  return direction(random).map((value, axis) => (around[axis] ?? 0) + value * reach) as Place;
};

/** Distant points around every scene, which give it depth. */
function dust(random: Random): Place {
  const [x, y, z] = direction(random);
  const reach = 6 + random() * 9;
  return [x * reach * 1.4, y * reach * 0.8, z * reach - 4];
}

// The logo, in units of its ring.
const HALF_GAP = Math.asin(4.8 / 10.4);
const FOOT = 7.2 / 10.4;
const LEG = 3.1 / 10.4;
const ARC = 2 * (Math.PI - HALF_GAP);
const RING = 2.7;

/** The omega of the logo as a tube. */
function onOmega(random: Random): Place {
  const side = random() < 0.5 ? -1 : 1;
  const along = random() * (ARC / 2 + LEG + FOOT);
  const [endX, endY] = [Math.sin(HALF_GAP), -Math.cos(HALF_GAP)];
  let [x, y] = [0, 0];
  if (along < ARC / 2) {
    [x, y] = [Math.sin(along), Math.cos(along)];
  } else if (along < ARC / 2 + LEG) {
    [x, y] = [endX, endY - (along - ARC / 2)];
  } else {
    [x, y] = [endX + along - ARC / 2 - LEG, endY - LEG];
  }
  const thickness = 0.42;
  return [
    side * x * RING + bell(random) * thickness,
    y * RING + 0.35 + bell(random) * thickness,
    bell(random) * thickness * 1.6,
  ];
}

const LAND = { width: 8.6, depth: 6, height: 3.8 };

/** Last year's CVEs as a ridge for each week: along the scores, and as high as their number. */
function landscapePlaces(model: LandscapeModel, random: Random) {
  const heightOf = (week: number, band: number) =>
    (model.weeks[week]?.scored[band] ?? 0) / model.highest;
  const spot = (week: number, band: number, height: number): Place => [
    (week / Math.max(model.weeks.length - 1, 1) - 0.5) * LAND.width,
    height * LAND.height - 1.5,
    (band / 19 - 0.5) * LAND.depth,
  ];
  return {
    any(): Place {
      const week = Math.floor(random() * model.weeks.length);
      const band = random() * 19;
      const low = Math.floor(band);
      const share = band - low;
      const eased = share * share * (3 - 2 * share);
      const height = heightOf(week, low) * (1 - eased) + heightOf(week, low + 1) * eased;
      return spot(week, band, height);
    },
    marked(index: number): Place | null {
      const { beacons } = model;
      const beacon = beacons[Math.floor(index * Math.max(beacons.length / 40, 1)) % beacons.length];
      return beacon
        ? spot(beacon.week, beacon.band, heightOf(beacon.week, beacon.band) + 0.16)
        : null;
    },
  };
}

/** A drawing of a graph. It stands for the idea and shows no real links. */
function graphPlaces(random: Random) {
  const nodes: { at: Place; size: number }[] = [{ at: [0, 0, 0], size: 0.45 }];
  while (nodes.length < 18) {
    const [x, y, z] = ball(random, 1);
    const at: Place = [x * 4, y * 3, z * 2.6];
    if (nodes.every((node) => Math.hypot(...at.map((v, i) => v - (node.at[i] ?? 0))) > 1.35)) {
      nodes.push({ at, size: 0.14 + random() * 0.24 });
    }
  }
  const links = nodes.flatMap((node, index) =>
    nodes
      .slice(0, index)
      .sort((a, b) => distance(a.at, node.at) - distance(b.at, node.at))
      .slice(0, 2)
      .map((other) => [node.at, other.at] as const),
  );
  return {
    any(): Place {
      if (random() < 0.5) {
        const node = nodes[Math.floor(random() * nodes.length)] ?? { at: [0, 0, 0], size: 0.3 };
        return ball(random, node.size, node.at);
      }
      const [from, to] = links[Math.floor(random() * links.length)] ?? [
        [0, 0, 0],
        [0, 0, 0],
      ];
      const share = random();
      return from.map(
        (value, axis) => value + ((to[axis] ?? 0) - value) * share + bell(random) * 0.025,
      ) as Place;
    },
    marked: (): Place => ball(random, 0.42),
  };
}

const distance = (a: Place, b: Place) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

/** The bars of the forecast, filled with as many points as each count is likely. */
function forecastPlace(
  { distribution, lower, upper }: NonNullable<SceneData["forecast"]>,
  random: Random,
) {
  const highest = Math.max(...distribution);
  // The long tail on the right would make every bar too thin to see.
  const shown = distribution.findLastIndex((share) => share > highest * 0.03) + 1;
  let sought = random() * distribution.slice(0, shown).reduce((sum, share) => sum + share, 0);
  let count = 0;
  while (count < shown - 1 && sought > (distribution[count] ?? 0)) {
    sought -= distribution[count] ?? 0;
    count += 1;
  }
  const slot = 8.6 / shown;
  const place: Place = [
    (count + 0.5 + (random() - 0.5) * 0.6) * slot - 4.3,
    ((distribution[count] ?? 0) / highest) * 4.4 * random() - 2.2,
    (random() - 0.5) * 0.35,
  ];
  return { place, outside: count < lower || count > upper };
}

/** A shield of evenly spaced points around a core. */
function shieldPlace(index: number, count: number): Place {
  const height = 1 - (2 * (index + 0.5)) / count;
  const angle = index * Math.PI * (3 - Math.sqrt(5));
  const radius = Math.sqrt(1 - height * height);
  return [Math.cos(angle) * radius * 2.9, height * 2.9, Math.sin(angle) * radius * 2.9];
}

export function buildShapes(count: number, data: SceneData): Shapes {
  const random = randomFrom(42);
  const marked = Math.max(Math.round(count * data.exploited), 24);
  const list = () => new Float32Array(count * 3);
  const shapes: Shapes = {
    marked,
    sentinel: list(),
    find: list(),
    connect: list(),
    forecast: list(),
    prepare: list(),
    outside: new Float32Array(count),
    seeds: new Float32Array(count * 4).map(random),
  };
  const landscape = data.landscape && landscapePlaces(data.landscape, random);
  const graph = graphPlaces(random);
  for (let index = 0; index < count; index++) {
    const at = index * 3;
    const isMarked = index < marked;
    const isDust = !isMarked && random() < 0.16;
    const around = dust(random);
    const omega = isMarked ? ball(random, 0.62, [0, 0.35, 0]) : isDust ? around : onOmega(random);
    shapes.sentinel.set(omega, at);
    shapes.find.set(
      isDust ? around : ((isMarked ? landscape?.marked(index) : landscape?.any()) ?? omega),
      at,
    );
    shapes.connect.set(isDust ? around : isMarked ? graph.marked() : graph.any(), at);
    if (data.forecast && !isDust) {
      const { place, outside } = forecastPlace(data.forecast, random);
      shapes.forecast.set(place, at);
      shapes.outside[index] = Number(outside);
    } else {
      shapes.forecast.set(isDust ? around : omega, at);
      shapes.outside[index] = Number(isDust);
    }
    shapes.prepare.set(
      isDust ? around : isMarked ? ball(random, 0.5) : shieldPlace(index - marked, count - marked),
      at,
    );
  }
  return shapes;
}
