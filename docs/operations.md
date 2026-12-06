# Operations

## Nightly run

`.github/workflows/nightly.yml` runs at 22:00 UTC (02:00 in the UAE): it pulls new papers from arXiv and Semantic
Scholar, tags at most 150 within the Claude usage limits, commits `data/`, and redeploys the site. Start it by hand
with **Actions → nightly → Run workflow** (or `gh workflow run nightly.yml -f cap=150 -f days=2`). Each run writes a
report to `data/runs/<date>-ingest.json` and `data/runs/<date>-tag.json`.

A usage limit ends the tagging step cleanly; the remaining items wait for the next night.

## One-time setup (the repository owner only)

The tagging step uses the owner's Claude subscription through a token that only the owner creates and stores.

```bash
# 1. Create a long-lived Claude Code token (opens a browser sign-in), and copy it.
claude setup-token

# 2. Create the protected environment that holds it, limited to the main branch.
gh api -X PUT repos/7abushahla/DeploymentRadar/environments/tagging \
  -F 'deployment_branch_policy[protected_branches]=false' -F 'deployment_branch_policy[custom_branch_policies]=true'
gh api -X POST repos/7abushahla/DeploymentRadar/environments/tagging/deployment-branch-policies -f name=main

# 3. Store the token in that environment, and the two API keys as repository secrets.
gh secret set CLAUDE_CODE_OAUTH_TOKEN --env tagging      # paste the token when asked
gh secret set OPENALEX_API_KEY                           # paste the key when asked
gh secret set S2_API_KEY                                 # paste the key when asked
```

To switch to an API key later, store `ANTHROPIC_API_KEY` in the same environment and set
`RADAR_MODEL_BACKEND: api` in the tagging step.

## Publishing the trends

Trend panels stay locked until the tagger passes its accuracy gate (`pipeline/config.py`, `PUBLISH_TRENDS`). Set it
to `True` only after the Phase 0 report shows the gate passed.
