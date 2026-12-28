import { useQuery } from "@tanstack/react-query";
import { api, type Session } from "./client";

/** Who is signed in, and whether this server offers sign-in. */
export const useSession = () =>
  useQuery({ queryKey: ["session"], queryFn: ({ signal }) => api.session(signal) });

/** Whether the person may use what is for analysts. Administrators may too. */
export const isAnalyst = (session?: Session) =>
  Boolean(session?.member && session.member.role !== "viewer");
