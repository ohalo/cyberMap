## Agent Skills

MCP gives the agent reach. But reach is not enough. The agent also needs to know **our way** of doing things - our steps, our format, our checklists. Stuffing all of these into the system prompt fills the context window fast.

So, here comes [**Agent Skills**](https://outcomeschool.com/blog/what-are-agent-skills) to the rescue.

**An Agent Skill is a folder of instructions, and optionally scripts and reference files, that an AI agent loads by itself only when the task actually needs it.**

Agent Skills were introduced by Anthropic in October 2025, and the format is open. Consider a new employee joining our team. We do not retrain them from zero. We hand them our team handbook with separate chapters - one for filing an expense, one for releasing software, one for writing a report. They open one chapter only when they face that job. A Skill is exactly one such chapter.

Inside the folder, there is one required file called `SKILL.md` with a `name`, a `description`, and the instructions. The magic is **progressive disclosure**, which means revealing information in stages, only as much as is needed right now:

```
   Level 1  ->  name + description only          (always loaded, tiny)
   Level 2  ->  the full SKILL.md instructions   (loaded when it matches)
   Level 3  ->  extra files in the folder        (loaded only if needed)
```

Level 1 costs only about a hundred tokens for each Skill. Level 2 is normally kept under five thousand tokens, and we pay that only for the one Skill we are actually using. So, fifty Skills at Level 1 cost about the same as the body of one single Skill. The agent behaves as if it knows fifty procedures in depth, while its context stays almost empty.

Let me tabulate the differences between Agent Skills and MCP for your better understanding.

| Point                  | Agent Skills                                    | MCP                                          |
| ---------------------- | ----------------------------------------------- | -------------------------------------------- |
| What it gives          | Know-how, our steps and our format              | Reach, a connection to outside systems       |
| What it is made of     | A folder of instructions, and sometimes scripts | A running program that offers tools and data |
| Question it answers    | How should this be done?                        | What can the agent reach?                    |
| Needs a server running | No                                              | Yes                                          |
| Best for               | Procedures, formats, style, checklists          | Databases, apps, live data, actions          |

In real work, we use both together. MCP connects the agent to our issue tracker, and a Skill tells it how our team writes an issue. There is also a third piece built almost exactly like a Skill: [OKF (Open Knowledge Format)](https://outcomeschool.com/blog/what-is-okf-open-knowledge-format), which writes down the knowledge about our data as a folder of plain markdown files, so any agent knows what our tables actually mean.
