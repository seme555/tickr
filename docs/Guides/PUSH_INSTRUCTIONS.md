# Instructions for Pushing Your Branch to GitHub

Since you're encountering a permission error when trying to push to the GitHub repository, you'll need to set up proper authentication. Here's how to do it:

## Step 1: Create a GitHub Personal Access Token (PAT)

1. Log in to your GitHub account
2. Click on your profile picture in the top-right corner
3. Select "Settings"
4. Scroll down and click on "Developer settings" on the left sidebar
5. Click on "Personal access tokens" and then "Tokens (classic)"
6. Click "Generate new token" and then "Generate new token (classic)"
7. Give your token a descriptive name (e.g., "Evizent Repo Access")
8. Select the following scopes:
   - `repo` (all repo-related permissions)
   - `workflow` (if you use GitHub Actions)
9. Click "Generate token"
10. **IMPORTANT**: Copy the generated token immediately and save it somewhere secure - you won't be able to see it again!

## Step 2: Use the Token to Push Your Changes

### Method 1: Update the Repository URL

1. Run the following command to update your repository URL to include your username and token:

```bash
git remote set-url origin https://{USERNAME}:{TOKEN}@github.com/Evizent/evizent-core.git
```

Replace:
- `{USERNAME}` with your GitHub username
- `{TOKEN}` with the Personal Access Token you just created

2. Push your branch:

```bash
git push -u origin sqlalchemy-session-improvements
```

### Method 2: Configure Git Credential Manager

If you're on Windows and have Git Credential Manager installed:

1. Push your branch and when prompted, enter your GitHub username
2. For the password, use your Personal Access Token instead of your GitHub password:

```bash
git push -u origin sqlalchemy-session-improvements
```

## Alternative: Create a Pull Request Manually on GitHub

If you prefer, you can create a pull request manually:

1. Create a new repository under your own GitHub account
2. Push your branch to your personal repository:

```bash
git remote add personal https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git push -u personal sqlalchemy-session-improvements
```

3. Go to https://github.com/Evizent/evizent-core
4. Click "Pull requests" and then "New pull request"
5. Click "compare across forks"
6. Select your repository and the `sqlalchemy-session-improvements` branch
7. Click "Create pull request"
8. Add a detailed description using the content from SESSION_IMPROVEMENTS.md
9. Click "Create pull request"

## Summary of Files Changed

Here's a summary of all the files that have been changed in your branch:

1. Core Session Management:
   - `evizent/api/data.py`: Enhanced SQLAlchemy session management with connection pooling and improved error handling

2. API File Refactoring:
   - `evizent/api/events.py`: Removed explicit session management
   - `evizent/api/fees.py`: Improved session handling
   - `evizent/api/seatpacks.py`: Fixed multiple session.commit() calls
   - `evizent/api/seats.py`: Refactored to use the db_session context manager
   - `evizent/api/venues.py`: Fixed session management

3. Scripts and Integrations:
   - `evizent/scripts/ingest_verified_datasets.py`: Refactored to use the db_session context manager
   - `evizent/scripts/ingest_event_fees.py`: Fixed session handling
   - `evizent/integrations/skybox.py`: Removed explicit session commit call
   - `evizent/integrations/ticketscom/event_xml.py`: Fixed session management in process_single_pricescale

4. Documentation:
   - `SESSION_IMPROVEMENTS.md`: Overview of all improvements
   - `SQLALCHEMY_SESSION_FIXES.md`: Technical details of fixes
   - `GITHUB_INSTRUCTIONS.md`: Instructions for pushing to GitHub
   - `session_refactoring_plan.md`: Overall refactoring plan 