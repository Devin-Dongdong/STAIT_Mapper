# Shared Branch Workflow Playbook

To collaborate effectively on the same branch, follow this **"Pull-Rebase-Push"** cycle. This keeps the history clean and minimizes merge conflicts.

---

## Action,Command,Frequency
- Sync, `git pull --rebase`,Start of day / after breaks

- Save,`git commit -m`,After every small success

- Share,`git push`,Once a task is stable

- Clean Up,`git stash`,To pull without committing

- Overview `git status` to see where youre at


### 1. Daily Start: Sync Your Local Environment
Before writing any code, ensure you are building on the latest version of the shared branch.
```bash
git checkout AI2C

git pull origin AI2C


### 2. Develop: Small Frequent Commits
git add <files>
git commit -m "brief description of change"

### 3. Integration
git pull --rebase origin AI2C


### 4. Handle Conflicts
git add <resolved-files>
git rebase --continue

### 5 Push. 
git push origin AI2C
