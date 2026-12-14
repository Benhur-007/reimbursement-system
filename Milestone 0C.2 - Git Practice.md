# Milestone 0C.2 · Your first Git exercise

Start in Terminal after the initial push. This exercise keeps your practice commit local and leaves the published project unchanged.

## 1. Inspect the starting point

```zsh
cd "$HOME/Desktop/Vibe Lab/Reimbursement System"
git status --short --branch
git log -1 --oneline
git remote -v
```

Look for `main...origin/main`. The first name is your local branch. The second is Git’s last known copy of the GitHub branch. If you see changed files, review them before continuing.

## 2. Make a branch and edit one file

```zsh
git switch -c practice/first-commit
code README.md
```

Add a sentence in your own words explaining why approved and paid amounts can differ. Save the file. Predict which command below will show the sentence.

```zsh
git status
git diff -- README.md
git add -- README.md
git diff -- README.md
git diff --cached -- README.md
```

The first diff shows your edit. After staging, the ordinary diff is empty because the edit is now in the proposed snapshot. The cached diff shows exactly what you staged. If the sentence needs work, edit, save and stage again.

## 3. Commit and compare

```zsh
git commit -m "Explain why an approved amount can differ from payment"
git log -1 --oneline
git diff main...HEAD -- README.md
git status
```

A commit records a local checkpoint. Once the working tree is clean, return to main and compare the histories.

```zsh
git switch main
git branch -vv
git log --oneline --graph --all -5
```

Your sentence remains on the practice branch. Switch back with `git switch practice/first-commit` whenever you want to revisit it.

## 4. Compare with GitHub

Open the [private repository](https://github.com/Benhur-007/reimbursement-system) while signed in. Check the Private badge and the main branch’s latest commit against `git log -1 --oneline`. The practice branch stays local because you have not pushed it. Confirm the original references and virtual environment are absent.

For a future feature, review the files and changes before publishing the branch and opening a pull request. Never force-add ignored files.
