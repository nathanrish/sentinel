import type { Post } from "../model";

export const migration: Post = {
  slug: "moving-to-post-quantum-cryptography",
  title:
    "Moving to post-quantum cryptography: half of the large sites have started, with half the job",
  summary:
    "Three standards are finished, and the dates for retiring RSA and elliptic curves are set and about to move forward. Measurements show quick progress on key exchange and none on certificates.",
  publishedOn: "2026-12-27",
  topics: ["post-quantum"],
  blocks: [
    { type: "heading", text: "What is ready to use" },
    {
      type: "table",
      caption: "Post-quantum standards by NIST",
      headings: ["Standard", "For", "Status"],
      rows: [
        ["ML-KEM, FIPS 203", "Exchanging keys", "Final since August 2024[@fips-203]"],
        ["ML-DSA, FIPS 204", "Signing", "Final since August 2024[@fips-204]"],
        [
          "SLH-DSA, FIPS 205",
          "Signing, based on hash functions",
          "Final since August 2024[@fips-205]",
        ],
        ["HQC", "Exchanging keys, as an alternative to ML-KEM", "In development[@ir-8547]"],
        ["FN-DSA", "Signing", "In development[@ir-8547]"],
        [
          "Nine more candidates",
          "Signing",
          "In a third round of about two years since May 2026[@nist-round-3]",
        ],
      ],
    },
    { type: "heading", text: "The dates" },
    {
      type: "list",
      items: [
        "NIST's report of October deprecates RSA, Diffie-Hellman and elliptic curves after 2030 and disallows them after 2035.[@ir-8547]",
        "On 3 December NIST announced a more aggressive timeline. Until it is published, the dates above are the current ones.[@nist-statement]",
        "US federal agencies have to move their most important systems to post-quantum key exchange by the end of 2030 and signatures by the end of 2031.[@eo-14412]",
        "The EU asks all member states to start by the end of 2026, and critical infrastructure to finish by the end of 2030.[@eu-roadmap]",
        "The UK's NCSC asks for the highest-priority work by 1 January 2031.[@ncsc-migration]",
      ],
    },
    { type: "heading", text: "Key exchange: about half of the large sites" },
    {
      type: "chart",
      title: "Sites that use post-quantum key exchange by default",
      scale: "linear",
      highest: 100,
      valueHeading: "Share of sites",
      marks: [
        { label: "July 2025", value: 31.26, shown: "31.3%" },
        { label: "November 2025", value: 47.37, shown: "47.4%" },
        { label: "March 2026", value: 49.22, shown: "49.2%" },
      ],
      basis:
        "Measured on 684,494 of the million most visited sites, those that answered from all 11 places in all three rounds. Public websites only, no internal systems. Preprint by Wickramasinghe and others.[@mind-the-gap]",
    },
    {
      type: "text",
      text: "A few providers did most of this: 94% of the sites have it from their infrastructure provider, and nearly 70% from Cloudflare or Fastly. It costs hardly any time, as the typical connection was no slower. An independent scan of 32,011 sites found a similar share, 49.3%.[@mind-the-gap][@readiness-2026]",
    },
    { type: "heading", text: "Certificates: none" },
    {
      type: "text",
      text: "Key exchange protects the content of a connection. Certificates prove who is on the other side, and there both studies found no post-quantum signature at all.[@mind-the-gap][@readiness-2026]",
    },
    {
      type: "text",
      text: "This is where Cloudflare and Chrome now put the pressure. Cloudflare says that 73% of the connections that people make to it are encrypted post-quantum, but still authenticated with classical certificates, and it wants to finish both in 2027. Chrome plans to support a new kind of post-quantum certificate early next year.[@cloudflare-2027][@chrome-p256]",
    },
    {
      type: "reading",
      text: "If your site is behind a large provider, your key exchange may be done without your having noticed. Your internal systems, VPNs, signed software and certificates are not, and no study here measured them. Begin with a list of where you use which algorithm. Long-lived things that are hard to change, such as keys built into devices, come early on it.[@nsa-advice][@mind-the-gap]",
    },
  ],
};
