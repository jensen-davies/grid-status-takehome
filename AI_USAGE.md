# AI usage

I used AI tools (Claude) throughout this project. This is a broad summary of
how, so reviewers know what to expect.

## How I used it

- **Scoping and research.** Talking through project ideas, checking data
  sources (EIA-930, boundary datasets) and their licenses.
- **Design.** Laying out options and trade-offs for each decision. I made
  every decision myself; they're logged in [DECISIONS.md](DECISIONS.md).
- **Writing code and docs.** Claude drafts changes as pull requests. I review
  each PR, ask for changes, and pull it into my local clone.
- **Review.** Using AI as a second reviewer for bugs and edge cases.

## How I kept quality up

- Every change goes through a PR that I read and can explain line by line.
- Claims about data and licenses are checked against the source (e.g. the
  Electricity Maps license file turned out to be AGPL, not ODbL as first
  assumed).
- Tests and linters run on the code, not just a read-through.
- [CLAUDE.md](CLAUDE.md) holds the working rules the AI follows in this repo.

## What I'd note

AI was fastest at research, boilerplate, and surfacing options. The value I
added was choosing between those options, keeping scope small, and catching
claims that didn't hold up.
