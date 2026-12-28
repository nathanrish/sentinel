import type { ReactNode } from "react";
import { AnalystsOnly } from "../components/AnalystsOnly";

export function InventoryReaders({ children }: { children: ReactNode }) {
  return (
    <AnalystsOnly
      title="Only analysts can read inventories"
      reason="An inventory shows where an organisation is weak, so it is not public."
    >
      {children}
    </AnalystsOnly>
  );
}
