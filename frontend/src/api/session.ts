import { useQuery } from "@tanstack/react-query";
import { api } from "./client";

/** Who is signed in, and whether this server offers sign-in. */
export const useSession = () =>
  useQuery({ queryKey: ["session"], queryFn: ({ signal }) => api.session(signal) });
