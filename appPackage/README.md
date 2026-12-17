# Teams app package

`manifest.json` uses `${{NAME}}` placeholders so no tenant- or subscription-specific value
is committed (FR-PLT-017). Build the zip with:

```bash
python scripts/build_app_package.py --teams-app-id <new GUID> --bot-id <bot app id> \
    --hostname <web app host name>       # writes appPackage/build/miles.zip
```

Upload the zip in Teams (or the Teams admin center), install it in each project team, and
consent to the resource-specific permission `ChannelMessage.Read.Group`: it lets Miles read
the messages of the teams it is installed in, and only those (FR-PLT-011, R-05).

`color.png` (192×192) and `outline.png` (32×32, white on transparent) are placeholders;
replace them with the real icons before the demo.
