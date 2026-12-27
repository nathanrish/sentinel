import type { Post } from "../model";

export const decemberFindings: Post = {
  slug: "ai-found-weaknesses-in-cryptography",
  title: "AI found weaknesses in the cryptography we use: what is known, and what is not",
  summary:
    "In early December two AI companies said that their models had found weaknesses in cryptography that protects the internet. They have not said which. This is what the original statements say, without the rumours.",
  publishedOn: "2026-12-27",
  topics: ["post-quantum", "ai-security"],
  blocks: [
    {
      type: "text",
      text: "On 5 December 2026, Anthropic and OpenAI said that their researchers had separately found weaknesses in some of the cryptography that protects the internet, while testing models that were not yet released. The weaknesses are in the mathematics itself. The companies told the US government, restricted access to the findings and are not publishing their methods. They say that the findings are no immediate threat to the public and do not affect NIST's post-quantum standards.[@anthropic-openai-statement]",
    },
    {
      type: "text",
      text: "Three days earlier the White House's cyber office, the NSA and CISA had said that recent advances “do not present an immediate and widespread threat” to existing cryptography, and had called for faster upgrades.[@us-joint-statement]",
    },
    { type: "heading", text: "Two findings that are easily confused" },
    {
      type: "text",
      text: "The unpublished weaknesses are one thing. Four papers on lattices that Anthropic published on 30 November are another, and the companies say that the two are unrelated.[@anthropic-openai-statement]",
    },
    {
      type: "table",
      caption: "The two findings side by side",
      headings: ["", "Lattice papers", "Undisclosed weaknesses"],
      rows: [
        [
          "What they concern",
          "Mathematical problems behind the new post-quantum standards.[@cirg-lattices]",
          "Some cryptography in use today. Which is not said.[@anthropic-openai-statement]",
        ],
        [
          "Is it published?",
          "Yes, with a proof that a computer has checked.[@lattice-paper]",
          "No.[@anthropic-openai-statement]",
        ],
        [
          "What it means in practice",
          "Not practical against ML-KEM and ML-DSA, the authors say.[@lattice-paper]",
          "No immediate and widespread threat, US agencies say.[@us-joint-statement]",
        ],
      ],
    },
    { type: "heading", text: "The new standards hold" },
    {
      type: "text",
      text: "ML-KEM and ML-DSA are the main post-quantum standards for exchanging keys and for signing. The lattice papers describe a quantum attack on related problems that is faster in theory, for ever larger sizes. The Cryptography Incident Review Group, several of whose members saw the results two weeks early, says it falls far short of compromising the standards: even 2¹⁰⁰⁰ quantum operations would be far below its cost for the smallest versions.[@cirg-lattices]",
    },
    {
      type: "list",
      items: [
        "NIST assessed the research and remains confident in its post-quantum standards.[@nist-statement]",
        "The UK's NCSC says that ML-KEM and ML-DSA are not threatened, and that turning the theory into an attack would take enormous resources.[@ncsc-research]",
      ],
    },
    { type: "heading", text: "What changed within days" },
    {
      type: "list",
      items: [
        "The NSA told owners of US national security systems to speed up their move to post-quantum cryptography immediately.[@nsa-advice]",
        "NIST will soon publish a more aggressive timeline for retiring the older algorithms. It has given no dates yet.[@nist-statement]",
        "Cloudflare moved its goal of being fully post-quantum from 2029 to 2027.[@cloudflare-2027]",
        "Anthropic and OpenAI plan to move their own systems in the first half of 2027.[@anthropic-openai-statement]",
        "Chrome intends to stop trusting certificate authorities that use ECDSA P-256 keys from 15 March 2027. Private certificate authorities that are trusted locally are not affected.[@chrome-p256]",
        "The NCSC kept its dates: the most important systems by 1 January 2031.[@ncsc-migration]",
      ],
    },
    { type: "heading", text: "It did not come from nowhere" },
    {
      type: "text",
      text: "In July, Anthropic reported that its model had found an attack on HAWK, a candidate for a future signature standard, that halves its effective key size. The same post describes a faster attack on AES-128 with 7 of its 10 rounds. Neither affects a system in use.[@claude-cryptanalysis]",
    },
    {
      type: "reading",
      text: "Nobody outside a small circle can check the central claim yet, and part of what is known comes from the companies that made it. We would not guess which algorithm is affected. The advice does not depend on the answer, though: find out where you use RSA, Diffie-Hellman and elliptic curves, and move key exchange first. That was right before December, and the main new fact is that official dates are about to get earlier.[@nist-statement][@anthropic-openai-statement]",
    },
  ],
};
