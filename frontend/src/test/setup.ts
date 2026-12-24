import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(cleanup);

// jsdom draws nothing and logs an error on every attempt. Null is what a browser without support returns.
HTMLCanvasElement.prototype.getContext = () => null;
