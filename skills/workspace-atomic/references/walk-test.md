# Walk test: do the notes work for a newcomer?

The audit weighs the notes; it cannot tell whether they are understood or true. The walk test does: someone with no memory opens the project and must find their way, like a replacement on their first morning with only the index card.

## When
- After a restructure or a tidy, on the projects touched.
- "Do my notes work?", "Claude gets lost in this project", before handing a project to someone.
- Several projects: the 3 used most, not all of them. It reads only: no yes needed.

## 1. Know the answers first
Before launching, write down the true answers from the facts, not from the notes: `git log -5 --format="%ad %s" --date=short`, dates of the latest files, the published version or page if there is one. A stale note gives a fluent wrong answer: comparing notes with notes misses it.

## 2. Send a newcomer
A fresh agent that saw nothing of this conversation, read only, one per project: a subagent, or from the projects folder `claude -p "<brief>" --allowedTools "Read,Glob,Grep"`. Neither available: the person pastes the brief in a new conversation. Never answer it yourself: you already know.

Brief (in their language), nothing more, no hint about where things are:

> Project "<name>", somewhere under <projects folder>. You know nothing about it. Read only, change nothing.
> 1. What is it, and for whom?
> 2. Where does it stand, and what is the next action?
> 3. Which rule must not be broken here?
> 4. <one real task of this project>: which file would you open or change first?
> For each answer: the file and line it comes from, or "not found". Do not guess. End with the list of every file opened, in order, and what made you hesitate or contradicted something else.

## 3. Grade
Pass = 4 right answers against step 1, in 3 notes opened at most (`INDEX.md` counts; a folder listing, or the code opened to check question 4, does not).
Check in the files every contradiction the newcomer reports before believing it. Two notes that disagree = not passed, even with the right answer: the next one may pick the other.

| What happened | Repair |
|---|---|
| Project not found, or two candidates | `INDEX.md`: one line per project, exact path, names that differ |
| Right answer, more than 3 notes | the fact goes up one level, or the entry file says which file to open |
| "Not found" | one line in the file where they looked first |
| Wrong answer, the note is outdated | correct or remove the note |
| Two notes disagree | one home, a link from the other (version online, live state: `PROGRESS.md`) |
| No clear next action | first line of `PROGRESS.md` |

Repair by moving, splitting or correcting, not by adding explanations. One plan, one yes for the repairs, then the test again with another newcomer, only on the projects repaired.

## 4. Report
One line per project: passed or not, files opened, what misled the newcomer, the repair.
