# Contributing

servitor is maintained by one person in their free time. You can write in English
or in French.

## Issues are open, pull requests are not

- Bugs and ideas are welcome: use the
  [issue forms](https://github.com/Thanaen/servitor/issues/new/choose).
- Security problems go through [SECURITY.md](SECURITY.md), never a public issue.
- Only collaborators can open pull requests. If you have a fix in mind, describe it
  in an issue. The code is under the [MIT license](LICENSE), so you can also change
  it in your own copy.

## For collaborators

- `main` only changes through a pull request, with the CI green and one approval on
  the last commit. Every conversation must be resolved.
- Squash-merge: GitHub then signs the commit, and `main` only takes signed commits.
- Commit messages and the comments in `src/` are in English. What people read in
  Discord is in both languages: write each text with `pick(english, fr, en)`. What
  only the model reads, and what a terminal shows, is in French.
- The commands that build and test are in the
  [README](README.md#développer). Run at least the first three before you open the
  pull request; the CI runs them too.
- What reaches `main` is published the next night and installs itself on every
  machine: the README says how.
