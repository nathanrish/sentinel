import type { Post } from "../model";

export const quantumEstimates: Post = {
  slug: "how-large-a-quantum-computer-breaks-rsa",
  title: "How large a quantum computer would break RSA? The estimates keep falling",
  summary:
    "In 2019 the best estimate was 20 million qubits. Papers from 2026 name tens of thousands. The machines they assume differ, and none of them exists yet.",
  publishedOn: "2026-12-27",
  topics: ["post-quantum"],
  blocks: [
    {
      type: "text",
      text: "A large quantum computer could break RSA and elliptic curves with Shor's algorithm. In 2019 Craig Gidney and Martin Ekerå estimated that breaking a 2048-bit RSA key takes 8 hours with 20 million noisy qubits. In 2025 Gidney brought that below one million qubits, in less than a week, with the same assumptions about the hardware.[@gidney-2025]",
    },
    {
      type: "text",
      text: "Two papers of 2026 go much lower by assuming other hardware. One uses atoms that can be moved around, the other “cat” qubits, which are built to suppress one of the two kinds of error.[@cain-2026][@pappalardo-2026]",
    },
    {
      type: "chart",
      title: "Physical qubits to break RSA-2048",
      scale: "logarithmic",
      valueHeading: "Physical qubits and time",
      marks: [
        {
          label: "2019, superconducting grid",
          value: 20_000_000,
          shown: "20 million, 8 hours",
        },
        {
          label: "2025, superconducting grid",
          value: 1_000_000,
          shown: "under 1 million, under a week",
        },
        { label: "March 2026, neutral atoms", value: 102_000, shown: "102,000, 97 days" },
        { label: "October 2026, cat qubits", value: 22_593, shown: "22,593, 3.14 days" },
      ],
      basis:
        "Estimates on paper, not measurements. Each step to the right is ten times as many qubits. The assumed machines differ in kind, speed and error rate, so the drop is not progress on one machine. The first two are from Gidney[@gidney-2025], the third from Cain and others[@cain-2026], the fourth from Pappalardo and others, who work with a maker of cat qubits[@pappalardo-2026].",
    },
    { type: "heading", text: "Elliptic curves fall faster" },
    {
      type: "text",
      text: "A 256-bit elliptic curve takes less time than RSA-2048. With atoms, RSA would take ten to a hundred times longer. With cat qubits it is about three days instead of one hour, although on a somewhat smaller machine.[@cain-2026][@pappalardo-2026]",
    },
    {
      type: "table",
      caption: "Estimates for a 256-bit elliptic curve",
      headings: ["Hardware", "Physical qubits", "Time", "Source"],
      rows: [
        [
          "Superconducting",
          "Under 500,000",
          "18 to 23 minutes",
          "Google and others[@babbush-2026]",
        ],
        ["Neutral atoms", "26,000", "A few days", "Cain and others[@cain-2026]"],
        ["Cat qubits", "At most 30,000", "1 hour", "Pappalardo and others[@pappalardo-2026]"],
      ],
    },
    { type: "heading", text: "The algorithm itself still improves" },
    {
      type: "text",
      text: "A paper of 17 December needs up to 20% fewer of the costly operations for RSA-2048 with as many logical qubits as before, or about 1,200 logical qubits at almost four times the operations. A logical qubit is an error-corrected one, made of many physical ones.[@shor-cuts]",
    },
    { type: "heading", text: "What the numbers leave out" },
    {
      type: "list",
      items: [
        "The estimate for atoms assumes an error-correction cycle of one millisecond. Its authors call their figures preliminary, and say that substantial engineering is still ahead. Atoms by the thousand have been trapped, but not yet used to compute at that scale.[@cain-2026]",
        "The estimate for cat qubits assumes that one kind of error does not occur at all. Without that assumption the figure doubles, to about 45,000.[@pappalardo-2026]",
        "The authors of the estimate for superconducting machines did not publish their circuits. They published a cryptographic proof that the circuits do what they say.[@babbush-2026]",
      ],
    },
    {
      type: "reading",
      text: "No paper says when such a machine will exist, and we do not either. What they show is that a plan which relies on “millions of qubits” is out of date. Data that must stay secret for ten years or more is exposed to anyone who records it today, so its key exchange should move first.[@ir-8547]",
    },
  ],
};
