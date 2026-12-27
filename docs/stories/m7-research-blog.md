# M7 stories: Research blog

Gate: a reader can follow every claim in every article to the paper or document that makes it.

### B1-01 Blog section
**Status:** Done

As a visitor, I want articles on current security research in a section of their own, so that I can follow the field
without searching the data pages.

| Case | Level | Given, when, then |
| --- | --- | --- |
| B1-01.1 | ui | Given the articles, when the blog opens, then each shows its title, date, topics and how many sources of which kind it has |
| B1-01.2 | ui | Given a topic, when it is chosen, then only its articles are listed and the address keeps the choice |
| B1-01.3 | ui | Given an address without an article, when it opens, then the page says so and links to the blog |
| B1-01.4 | e2e | Given a visitor, when they open the blog from the menu and choose an article, then they reach a source from a claim in it |

### B1-02 Tagged sources
**Status:** Done

As a reader, I want each claim tied to its actual source, so that I can check it and judge its weight.

| Case | Level | Given, when, then |
| --- | --- | --- |
| B1-02.1 | ui | Given an article, when shown, then its citations are numbered in order and each leads to its entry in the list of sources |
| B1-02.2 | ui | Given a source, when listed, then it shows its authors, date, kind, link and how much of it was read, and a preprint is called not peer reviewed |
| B1-02.3 | ui | Given the text of all articles, when checked, then every passage, table and chart cites a known source or is marked as our own reading |
| B1-02.4 | ui | Given an article, when shown, then it says that an AI model wrote it and who makes that model |
| B1-02.5 | manual | Given a new or changed article, when reviewed, then each claim was compared with its source, as [the review](../research/blog-review.md) asks |

### B1-03 Charts in articles
**Status:** Done

As a reader, I want key results drawn, so that I grasp them at a glance.

| Case | Level | Given, when, then |
| --- | --- | --- |
| B1-03.1 | ui | Given a chart, when shown, then its source, its limits and the same data as a table are there |
