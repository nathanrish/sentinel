import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LogIn, LogOut } from "lucide-react";
import { useSearchParams } from "react-router";
import { api, SIGN_IN_ADDRESS } from "../api/client";

/** Who is signed in. Shows nothing on a server without sign-in, or while that is unknown. */
export function Account() {
  const queries = useQueryClient();
  const [search] = useSearchParams();
  const session = useQuery({ queryKey: ["session"], queryFn: ({ signal }) => api.session(signal) });
  const signOut = useMutation({
    mutationFn: api.signOut,
    onSuccess: () => queries.invalidateQueries({ queryKey: ["session"] }),
  });

  const member = session.data?.member;
  const failure = signOut.error?.message;
  if (!member && !session.data?.sign_in) {
    return <div className="mt-auto" />;
  }
  return (
    <section
      aria-label="Account"
      className="mt-auto flex flex-wrap items-center gap-x-3 px-5 pb-3 lg:mb-4 lg:px-3 lg:pb-0"
    >
      {member ? (
        <>
          <p className="min-w-0 flex-1 lg:mb-2 lg:basis-full">
            <span className="block truncate font-medium">{member.name}</span>
            <span className="block text-sm text-muted first-letter:uppercase">{member.role}</span>
          </p>
          <button
            type="button"
            onClick={() => signOut.mutate()}
            disabled={signOut.isPending}
            className="field flex items-center gap-2 text-muted lg:w-full"
          >
            <LogOut aria-hidden="true" className="size-4" />
            Sign out
          </button>
        </>
      ) : (
        <a href={SIGN_IN_ADDRESS} className="field flex items-center gap-2 text-muted lg:w-full">
          <LogIn aria-hidden="true" className="size-4" />
          Sign in with Google
        </a>
      )}
      {!member && search.get("sign-in") === "failed" && (
        <p role="alert" className="mt-2 w-full text-sm">
          You are not signed in. Try again, and choose your account at Google.
        </p>
      )}
      {failure && (
        <p role="alert" className="mt-2 w-full text-sm">
          {failure}
        </p>
      )}
    </section>
  );
}
