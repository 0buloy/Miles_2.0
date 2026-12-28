# Teams app package

`manifest.json` uses `${{NAME}}` placeholders so no tenant- or subscription-specific value
is committed (FR-PLT-017). Build the zip with:

```bash
python scripts/build_app_package.py --bot-id <bot app id> --hostname <web app host name>
```

```bash
pwsh scripts/upload_teams_app.ps1 -TenantId <Microsoft 365 tenant ID>
```

The second command adds the zip (`appPackage/build/miles.zip`) to the tenant's own Teams
apps, or updates it there: raise `version` in `manifest.json` first. Teams checks more than
the manifest schema does, for example `supportsChannelFeatures` (R-05). The deploy prints both
with your values filled in. Then install Miles in each project team and consent to the resource-specific permission `ChannelMessage.Read.Group`: it lets Miles read
the messages of the teams it is installed in, and only those (FR-PLT-011, R-05).

`color.png` (192×192) and `outline.png` (32×32, white on transparent) are placeholders;
replace them with the real icons before the demo.
