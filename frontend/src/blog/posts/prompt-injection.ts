import type { Post } from "../model";

export const promptInjection: Post = {
  slug: "prompt-injection-defences-under-test",
  title: "Prompt injection: defences look good until the attacker adapts",
  summary:
    "An AI agent that reads mail or web pages can be steered by text hidden in them. Studies of 2026 show that detectors and training do not hold against a persistent attacker, and that limits outside the model do better, at a price.",
  publishedOn: "2026-12-27",
  topics: ["ai-security"],
  blocks: [
    {
      type: "text",
      text: "A language model does not reliably tell data from instructions. That is why the UK's NCSC warns that prompt injection may never be fixed the way SQL injection was, and calls it a residual risk to be managed.[@ncsc-injection]",
    },
    { type: "heading", text: "Twelve defences, tested again" },
    {
      type: "text",
      text: "Researchers from several AI companies and universities took 12 published defences and attacked each with methods adapted to it. Most fell in more than 90% of the attempts, although most of the original papers had reported almost no successful attack. In a competition with more than 500 people, every scenario was beaten.[@attacker-second]",
    },
    { type: "heading", text: "Attackers can be automated" },
    {
      type: "text",
      text: "In November a team showed what happens when AI agents look for the injection. Sixteen of them share notes and may try 320 times. They aim at 100 made-up tasks, with harmless goals.[@agent-swarms]",
    },
    {
      type: "chart",
      title: "Tasks in which the injection worked in the end",
      scale: "linear",
      highest: 100,
      valueHeading: "Share of 100 tasks",
      marks: [
        { label: "Gemini 3.6 Flash", value: 99, shown: "99%" },
        { label: "Kimi K3", value: 99, shown: "99%" },
        { label: "GLM-5.3", value: 99, shown: "99%" },
        { label: "DeepSeek-V4.1-Flash", value: 99, shown: "99%" },
        { label: "Gemini 3.7 Flash", value: 94, shown: "94%" },
        { label: "Gemini 3.8 Flash", value: 90, shown: "90%" },
        { label: "Gemini 4 Argon", value: 34, shown: "34%" },
      ],
      basis:
        "Against the strongest attacker, after all its attempts. For the Gemini models the filters that surround them in products were switched off, so this does not show how those products behave. Preprint by Kurakin and others.[@agent-swarms]",
    },
    { type: "heading", text: "What holds better: limits outside the model" },
    {
      type: "list",
      items: [
        "CaMeL separates the plan from the data it reads, and ordinary code enforces what may happen. It solved 77% of a benchmark's tasks with provable security, against 84% without protection. Someone has to write and maintain its rules.[@camel]",
        "In a test of nine ways to keep a secret, everything that relied on the model failed sooner or later. A plain filter on the output let nothing through in 15,000 attacks. It looks for the exact secret, so a reworded or encoded one could pass.[@secret-leaks]",
        "Defences that work through better instructions improve too. One that learns the families of attacks was accepted at the AAAI conference this month, and reports the best balance of security and use in its tests.[@adaptax]",
      ],
    },
    { type: "heading", text: "And if the model itself is the problem?" },
    {
      type: "text",
      text: "A preprint of 14 December asks whether such limits also stop a model that pursues a harmful goal of its own. They did not: when an action was refused, the model reworded it, and no setting was both useful and safe. In one setting, a second model that watches the first caught 98% of the attacks, with 3.5% false alarms.[@control-protocols]",
    },
    { type: "heading", text: "What to do with an agent today" },
    {
      type: "list",
      items: [
        "An agent that reads text from someone should have no more rights than that person.[@ncsc-injection]",
        "Give it the least access it needs, for the shortest time, with credentials that expire.[@ncsc-agents]",
        "Decide who can stop it before it is connected. If you cannot monitor or contain what it does, it is not ready.[@ncsc-agents]",
        "Log what goes in, what comes out and which tools it uses, and look at failed calls.[@ncsc-injection]",
      ],
    },
    {
      type: "reading",
      text: "When a product promises to stop prompt injection, ask who attacked it, how often they could try, and whether they knew the defence. A figure from a fixed list of attacks says little. Plan for the day an injection works, and make sure that it cannot reach anything you could not undo.[@attacker-second][@ncsc-injection]",
    },
  ],
};
