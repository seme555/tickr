# Instructions for Creating a New Branch and Pushing Changes to GitHub

Follow these step-by-step instructions to create a new branch on your GitHub repository and push the session management improvements.

## Prerequisites

1. Make sure Git is installed on your system
2. Ensure you have access to the GitHub repository

## Step 1: Install Git (if needed)

If Git is not already installed:

1. Download Git from [https://git-scm.com/downloads](https://git-scm.com/downloads)
2. Run the installer and follow the installation steps
3. Restart your computer to ensure the PATH is updated

## Step 2: Configure Git

Open a command prompt or PowerShell and run:

```bash
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

## Step 3: Clone the Repository (if you don't have it locally)

```bash
git clone https://github.com/YOUR_USERNAME/evizent-core.git
cd evizent-core
```

## Step 4: Create a New Branch

```bash
git checkout -b sqlalchemy-session-improvements
```

## Step 5: Stage the Modified Files

```bash
git add evizent/api/data.py
git add evizent/scripts/ingest_verified_datasets.py
git add evizent/integrations/skybox.py
git add evizent/integrations/ticketscom/event_xml.py
git add SESSION_IMPROVEMENTS.md
```

## Step 6: Commit the Changes

```bash
git commit -m "Improved SQLAlchemy session management across codebase"
```

## Step 7: Push to GitHub

```bash
git push -u origin sqlalchemy-session-improvements
```

## Step 8: Create a Pull Request

1. Go to your GitHub repository in your web browser
2. You should see a notification about your recently pushed branch
3. Click "Compare & pull request"
4. Add a title and description for your pull request
   - Use the content from SESSION_IMPROVEMENTS.md for the description
5. Click "Create pull request"

## Notes

- If you encounter authentication issues, you may need to set up a Personal Access Token (PAT)
- If you're unfamiliar with Git, consider using a Git GUI client like GitHub Desktop, which simplifies this process 