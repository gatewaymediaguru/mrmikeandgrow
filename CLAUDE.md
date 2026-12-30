# Working in this repo

**This repo is public. Every branch, commit, pull request, comment and deleted file can be read by anyone, for good.** There is no "held" area here, and an unmerged pull request is not private.

## Before anything is pushed
1. Work that is unfinished, waiting for a yes, unreleased or for sale starts and stays in the private repo. Only the approved, finished piece comes here.
2. Run `python3 .github/scripts/shield.py`. In a Claude Code session opened in this repo, a hook runs it before every `git push` and blocks an unsafe one. Never go around it.
3. If the shield refuses a new kind of file, stop and ask why it belongs here. Add it to `ALLOWED` only in a pull request that says so.
4. Commit messages, branch names, pull request text and comments are public too. Leave out private names, plans, people's details and links to private files.

## Never here
Keys, tokens or webhook addresses; private document links; ownership or holding names; details about families or children; source files of paid products (full PDFs, print masters); unreleased story, app or song material.

## If something slips
Tell Michael at once. A key is revoked and replaced first. Removing the file does not take it back: old commits and pull requests stay readable.

## How to change the site
Branch, pull request, green `checks`, review, merge. `main` is what visitors see, so merging is publishing: a new page goes live only with Michael's yes. Edit `content/`, run `python3 build.py`, commit both.

## End of every session
Close with three lines for Michael: DID (what finished), NEXT (the next step and who owns it) and NEEDS MICHAEL (the one thing waiting on him, or none). Post them where the private repo's CLAUDE.md says, never in this repo.
