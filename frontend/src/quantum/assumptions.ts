import type { CryptoSystem, PlanningAssumptions, YearRange } from "../api/client";

/** The names of the fields for years, for one system or for all others. */
export const yearFields = (what: "horizon" | "secret" | "move", system = "") => ({
  low: `${what}-low:${system}`,
  high: `${what}-high:${system}`,
});

export const signsOnly = ({ purposes }: CryptoSystem) =>
  purposes.length === 1 && purposes[0] === "signature";

/** One number stands for both ends. Null if there is none, since a guess would hide that. */
function readRange(
  fields: FormData,
  names: { low: string; high: string },
  about: string,
): YearRange | null {
  const low = String(fields.get(names.low) ?? "");
  const high = String(fields.get(names.high) ?? "");
  if (low === "" && high === "") {
    return null;
  }
  const range = { low: Number(low || high), high: Number(high || low) };
  if (range.low > range.high) {
    throw new Error(`The first number has to be the smaller one: ${about}.`);
  }
  return range;
}

/** What the analyst entered. The years for all systems count where a system has none of its own. */
export function readAssumptions(fields: FormData, systems: CryptoSystem[]): PlanningAssumptions {
  const horizon = readRange(fields, yearFields("horizon"), "years until a quantum computer");
  if (!horizon) {
    throw new Error("Enter the years until a quantum computer could break today's cryptography.");
  }
  const forAll = {
    secret: readRange(fields, yearFields("secret"), "every other system, secrecy"),
    move: readRange(fields, yearFields("move"), "every other system, move"),
  };
  return {
    horizon,
    horizon_basis: String(fields.get("basis")),
    needs: systems.map((system) => ({
      system: system.ref,
      secret_for: signsOnly(system)
        ? null
        : (readRange(fields, yearFields("secret", system.ref), `${system.name}, secrecy`) ??
          forAll.secret),
      move_takes:
        readRange(fields, yearFields("move", system.ref), `${system.name}, move`) ?? forAll.move,
    })),
  };
}
