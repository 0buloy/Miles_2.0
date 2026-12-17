# Kickoff template

Miles needs this information to start a new project. You can:

- say *"@Miles, kick off a new project"* and fill in the form Miles sends, **or**
- copy this template, fill it in, and paste it after *"@Miles, kick off a new project"*.
  Miles fills in the form from it, and you check it and tap **Draft the kickoff**.

Nothing is created until you approve the review card that follows.

```
Kickoff template
- Project name: 
- Customer name: 
- Start date: 
- Go-live date: 
- Products in scope: 
- Proposal document: 
- BOM document: 
- Deputy PM: 
- Team members: 
- Phase leads: 
- Other customer names to hide: 
- Channel type: 
- Weekly link check: 
- Change alerts: 
- Notes for Miles: 
```

## What each line means

| Field | Required | Example | Used for |
|---|---|---|---|
| Project name | **Yes** | Project Unicorn | The channel and plan name (50 characters at most) and the project id (`unicorn`) |
| Customer name | **Yes** | Tailspin Toys | The project record; removed from lessons before they are shared |
| Start date | **Yes** | 2027-01-11 | First dates of the first phase |
| Go-live date | **Yes** | 2027-04-02 | End of the last phase; Miles warns if the proposal's phases run past it |
| Products in scope | **Yes** | entra-id, intune | Finding lessons from earlier projects. Choose from: exchange-online, teams, sharepoint, intune, entra-id, defender, purview, power-bi, other |
| Proposal document | **Yes** | Kickoff/Unicorn proposal.docx | What Miles reads to draft requirements, phases, milestones, tasks and risks. Put it in the delivery team's *Kickoff* folder, or paste a link. For a private channel, Miles moves it into the channel's files after kickoff |
| BOM document | No | Kickoff/Unicorn BOM.xlsx | Products, quantities and unclear lines to check |
| Deputy PM | No | ravi@contoso.com | Can approve changes when you are away |
| Team members | No | ken@contoso.com, mia@contoso.com | Added to the delivery team and to the project channel; only they, you and the deputy see a private channel; they can ask Miles about the project |
| Phase leads | No | Design=ken@contoso.com, Build=mia@contoso.com | Tasks in that phase are assigned to that person at kickoff |
| Other customer names to hide | No | Tailspin, TT Retail | Also removed from lessons before they are shared |
| Channel type | No (default: private) | private or standard | Private: only you, the deputy and the members above see the channel, its files and its plan. Standard: everyone in the delivery team can see it |
| Weekly link check | No (default: yes) | yes | The Monday card about tasks with no reason |
| Change alerts | No (default: yes) | yes | Cards when a Planner change puts a milestone at risk |
| Notes for Miles | No | Pilot users are in the Oslo office | Anything the documents don't say. Miles reads it as information |

## What Miles works out by itself

- **Your role**: you become the project's PM.
- **Channel name and project id**: from the project name, made unique (*Unicorn (2)*).
- **Project email**: `miles-intake+<project id>@…`. Ask the customer to copy it on change requests.
- **Phases, milestones, requirements, prerequisites, risks and tasks**: from the documents.
- **Lessons**: from approved lessons with the same products.
- **First dates**: from your start and go-live dates and the proposal's week numbers. You
  can change milestone dates on the review card.

## What Miles creates when you approve

1. The project's own **private** channel in the delivery team, with you and the deputy as
   owners and the people you named as members (unless you chose standard).
2. A Planner plan that only those people can open, as a tab in the channel, with a
   bucket per phase.
3. The requirements, prerequisites, milestones and risks, all linked.
4. The Planner tasks, each with a *Why* note, first dates and the phase lead.
5. Roles, project email, your alert settings and the baseline.
6. A welcome post in the channel.
7. Within about an hour: folders *01 Proposal* to *05 Handover* in the channel's files,
   with the proposal and BOM filed (and removed from the shared *Kickoff* folder). Teams
   sets up a private channel's files in the background, so Miles finishes this part
   after the rest and tells you when it is done.

If any of steps 1 to 6 fails, Miles undoes everything it created and tells you which step
failed. If step 7 cannot finish within a day, Miles tells you what is left.

If your organisation does not let apps into private channels yet, Miles says so on the
review card and sends its posts to you in personal chat instead.
