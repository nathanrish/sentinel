import type { Post } from "../model";
import { aiAttackers } from "./ai-attackers";
import { decemberFindings } from "./december-findings";
import { migration } from "./migration";
import { promptInjection } from "./prompt-injection";
import { quantumEstimates } from "./quantum-estimates";

/** The newest first. The first one leads the page. */
export const POSTS: Post[] = [
  decemberFindings,
  quantumEstimates,
  migration,
  aiAttackers,
  promptInjection,
];
