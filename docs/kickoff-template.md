# Kickoff template

Miles needs this information to start a new project. You can:

- send Miles the proposal and BOM in personal chat (drag the files in), say *"kick off a
  new project"*, and fill in the form Miles sends, **or**
- do the same and paste this template, filled in, after *"kick off a new project"*.
  Miles fills in the form from it, and you check it and tap **Draft the kickoff**.

The files you send stay private to you until Miles files them in the project's new team.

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
| Proposal document | **Yes** | Unicorn proposal.docx | What Miles reads to draft requirements, phases, milestones, tasks and risks. Send the file to Miles in personal chat first; the form lists the files you sent |
| BOM document | No | Unicorn BOM.xlsx | Products, quantities and unclear lines to check. Send it the same way |
| Deputy PM | No | ravi@contoso.com | A second owner of the project team; can approve changes when you are away |
| Team members | No | ken@contoso.com, mia@contoso.com | Members of the project's team; only they, you and the deputy can see the team. They can ask Miles about the project |
| Phase leads | No | Design=ken@contoso.com, Build=mia@contoso.com | Tasks in that phase are assigned to that person at kickoff |
| Other customer names to hide | No | Tailspin, TT Retail | Also removed from lessons before they are shared |
| Channel type | No (default: standard) | standard or private | Only shown if your organisation has turned on private channels. Standard: everyone in the project team sees the project channel. Private: only you, the deputy and the members above, not people added to the team later |
| Weekly link check | No (default: yes) | yes | The Monday card about tasks with no reason |
| Change alerts | No (default: yes) | yes | Cards when a Planner change puts a milestone at risk |
| Notes for Miles | No | Pilot users are in the Oslo office | Anything the documents don't say. Miles reads it as information |

## What Miles works out by itself

- **Your role**: you become the project's PM and an owner of its team.
- **Team name, team alias and project id**: from the project name, made unique
  (*Project Unicorn*, `proj-unicorn`, `unicorn`; then *Unicorn (2)* …).
- **Project email**: `miles-intake+<project id>@…`. Ask the customer to copy it on change requests.
- **Phases, milestones, requirements, prerequisites, risks and tasks**: from the documents.
- **Lessons**: from approved lessons with the same products.
- **First dates**: from your start and go-live dates and the proposal's week numbers. You
  can change milestone dates on the review card.

## What Miles creates when you approve

1. The project's own **team**, private, with you and the deputy as owners and the people
   you named as members. Only they can see it.
2. A **Delivery** channel in that team (standard, unless you chose private).
3. A Planner plan owned by the team, as a tab in the Delivery channel, with a bucket per
   phase.
4. The requirements, prerequisites, milestones and risks, all linked.
5. The Planner tasks, each with a *Why* note, first dates and the phase lead.
6. Roles, project email, your alert settings and the baseline.
7. A welcome post in the Delivery channel.
8. Within about an hour: folders *01 Proposal* to *05 Handover* in the channel's files,
   with the proposal and BOM you sent filed in *01 Proposal*. Teams sets up a new team's
   files in the background, so Miles finishes this part after the rest and tells you when
   it is done.

If any of steps 1 to 7 fails, Miles deletes the new team, which removes everything it
created, and tells you which step failed. If step 8 cannot finish within a day, Miles
tells you what is left.
