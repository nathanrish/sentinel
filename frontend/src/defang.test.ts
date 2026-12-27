import { expect, test } from "vitest";
import { defang } from "./defang";

test.each([
  ["doxbin.cy", "doxbin[.]cy"],
  ["https://evil.test/a.php?b=1", "hxxps[://]evil[.]test/a[.]php?b=1"],
  ["HTTP://EVIL.TEST", "hxxp[://]EVIL[.]TEST"],
  ["192.0.2.1", "192[.]0[.]2[.]1"],
  ["me@evil.test", "me[@]evil[.]test"],
  ["пример.рф", "пример[.]рф"],
  ["Vidar C&C", "Vidar C&C"],
])("[G6-01.2] %s is defanged", (text, expected) => {
  expect(defang(text)).toBe(expected);
});
