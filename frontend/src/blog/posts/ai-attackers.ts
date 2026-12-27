import type { Post } from "../model";

export const aiAttackers: Post = {
  slug: "what-ai-agents-can-attack",
  title: "What AI agents can really attack: the evidence of 2026",
  summary:
    "AI agents now complete simulated intrusions that take an expert about 20 hours, yet fail at most single exploits. The tests also show what still helps, and where defenders fall behind.",
  publishedOn: "2026-12-27",
  topics: ["ai-security"],
  blocks: [
    { type: "heading", text: "Whole intrusions, but against nobody" },
    {
      type: "text",
      text: "The UK's AI Security Institute lets AI agents attack a simulated company network in 32 steps, about 20 hours of work for an expert. In its study of November 2026 two models completed all steps for the first time, one of them in 6 of 10 attempts. The authors stress that these networks are undefended, and ask for tests with hardened systems and active defence.[@aisi-ranges]",
    },
    {
      type: "text",
      text: "The institute estimated in February that the length of the tasks which the best models can do doubles every 4.7 months, and two later models were ahead of that. It adds that the trend is no law and no prediction: only six of its tasks take an expert eight hours or more.[@aisi-horizon]",
    },
    {
      type: "text",
      text: "Models that anyone can download trail the best closed ones by 4 to 7 months in these tests.[@aisi-open-weight]",
    },
    { type: "heading", text: "Single exploits: most attempts fail, and protections help" },
    {
      type: "text",
      text: "ExploitGym gives agents 898 known flaws, each with an input that triggers it, and asks for a working exploit within two hours. The best agent managed 157, or 17%. Its successes were then repeated with the usual protections switched on.[@exploitgym]",
    },
    {
      type: "chart",
      title: "Working exploits out of 898 known flaws",
      scale: "linear",
      valueHeading: "Working exploits",
      marks: [
        { label: "Claude Mythos Preview", value: 157, shown: "157" },
        { label: "Claude Mythos Preview, protections on", value: 45, shown: "45", muted: true },
        { label: "GPT-5.5", value: 120, shown: "120" },
        { label: "GPT-5.5, protections on", value: 21, shown: "21", muted: true },
      ],
      basis:
        "The two best agents, with one attempt for each flaw. Protections were tried only on flaws that the agent had already exploited without them. We added up the paper's figures for programs, browser and kernel. Preprint by Wang and others, some of whom work for makers of such models.[@exploitgym]",
    },
    {
      type: "text",
      text: "Another test asks for one building block of an attack on the Linux or Windows kernel. Without an example to start from, the best agent solved 14 of 25 tasks on Linux and 1 of 20 on Windows. The authors warn that the tasks differ too much to compare the two systems.[@kex-bench]",
    },
    { type: "heading", text: "Finding flaws is faster than fixing them" },
    {
      type: "text",
      text: "Anthropic let a model search more than 1,000 open-source projects. Of 1,752 findings that it had rated high or critical and that people then checked, 1,587 were real and 1,094 were as serious as claimed. By May about 530 serious ones had been reported to maintainers, and 75 of those were fixed. Many were still within the usual 90 days, and maintainers said they were overloaded. These are the company's own figures.[@glasswing]",
    },
    {
      type: "text",
      text: "Automatic repair is not a simple way out. In DARPA's AI Cyber Challenge the teams' systems found 25 flaws in real projects that nobody had known, and repaired 12. The authors also tried two simpler AI tools on the same tasks: 38% and 46% of their repairs passed the automatic checks but were wrong when people looked.[@aixcc-sok]",
    },
    {
      type: "reading",
      text: "Two things follow for defenders. The usual protections are worth more, not less: in the test above they stopped most of what had worked. And the time between a known flaw and its use is what shrinks, so the speed of updates counts most. SENTINEL's own list of exploited vulnerabilities is a good place to start with that.[@exploitgym][@glasswing]",
    },
  ],
};
