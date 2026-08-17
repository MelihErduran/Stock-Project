# GitHub access for judges

Devpost requires repository access for:

- `testing@devpost.com`
- `judging@hacker.fund`

## Steps

1. Open your GitHub repo → **Settings** → **Collaborators** (or **Manage access** for org repos).
2. **Add people** → invite both emails (they map to GitHub accounts used by XPRIZE).
3. Permission: **Read** is sufficient.
4. Note the **commit hash** or **release tag** matching the deployed Cloud Run image.

## README requirements

Ensure root [README.md](../../README.md) includes:

- Public product URL (`https://.../v3/demo`)
- One-paragraph what it does
- How to run locally (`./signal start`)
- Link to [infra/gcp/README.md](../../infra/gcp/README.md) for production deploy

## Optional: release tag

```bash
git tag -a v3-hackathon-submit -m "XPRIZE submission deploy"
git push origin v3-hackathon-submit
```

Put tag name in Devpost submission notes.

## Checklist

- [ ] `testing@devpost.com` invited
- [ ] `judging@hacker.fund` invited
- [ ] README lists public URL
- [ ] Deployed commit hash documented below

```
Deployed commit:
Public URL:
API health URL:
```
