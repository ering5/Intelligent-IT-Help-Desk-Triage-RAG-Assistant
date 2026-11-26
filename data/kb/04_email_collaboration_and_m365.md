# SOP-004: Email, Collaboration, and Microsoft 365 Support

**Owner:** Collaboration & Productivity  
**Applies To:** Exchange Online, Outlook, Microsoft Teams, OneDrive, SharePoint, Slack  
**Last Reviewed:** 2026-10-18

## 1. Outlook Sync Failures & OST Corruption

### Symptoms
Outlook stuck on `Updating Inbox`, search returning no results, or `Cannot start Microsoft Outlook / OST file cannot be accessed`.

### Resolution Steps
1. Verify service health at `https://status.corp.example.com` and Microsoft 365 Admin Center to rule out a tenant-wide outage.
2. Confirm the user can send and receive mail in **Outlook on the Web (`https://outlook.office.com`)**.
3. Rebuild the local Outlook profile / OST cache:
   - Close Outlook completely (verify `OUTLOOK.EXE` is not running in Task Manager).
   - Navigate to `%LOCALAPPDATA%\Microsoft\Outlook\`, rename the `.ost` file to `.ost.bak`.
   - Reopen Outlook to trigger a fresh sync from Exchange Online.
4. For macOS Outlook sync issues: go to `Tools -> Accounts -> [Account] -> Reset Account`.
5. If mailbox quota exceeds **95% of 100 GB**, enable **Exchange Online Auto-Expanding Archive** (`Enable-Mailbox -Identity user@corp.example.com -Archive`) and apply the 2-year Archive retention policy.

## 2. Shared Mailboxes & Distribution Lists

- **Shared Mailbox Access:** Requires approval from the mailbox owner or department manager. Grant `Full Access` and `Send As` in Exchange Admin Center; allow up to **60 minutes** for automapping in Outlook.
- **Distribution List (DL) vs. Microsoft 365 Group:** Use Security-Enabled DLs for mail routing only; use M365 Groups when a shared SharePoint site and Teams channel are needed.
- **External Sender Blocked / Quarantined Email:** Users can preview and request release of quarantined emails at `https://security.microsoft.com/quarantine`. Help desk must NEVER release emails flagged as `High Confidence Phish` or containing executable attachments — escalate those to **Security Operations Center (SOC)**.

## 3. Microsoft Teams & Slack Issues

### Teams Audio, Video, or Screen Share Failure
1. Verify OS microphone/camera/screen-recording permissions (especially on macOS under `System Settings -> Privacy & Security -> Screen Recording`).
2. Clear the Microsoft Teams cache:
   - **Windows:** Quit Teams, delete `%LOCALAPPDATA%\Packages\MSTeams_8wekyb3d3bbwe\LocalCache\Microsoft\MSTeams`, relaunch.
   - **macOS:** Quit Teams, run `rm -rf ~/Library/Group\ Containers/UBF8T346G9.com.microsoft.teams/Library/Caches/*`, relaunch.
3. Test in Teams Web (Chrome/Edge) to isolate desktop client vs. network issues.

### Slack Channel Creation & External Guest Access
- Single-Channel Guests and Slack Connect external workspaces require **Manager approval** plus **InfoSec domain review** (verified against the approved partner list).
- Standard Slack workspace provisioning is automatic via Okta group `APP-Slack-Users`.

## 4. OneDrive & SharePoint Sync Conflicts

1. Look for the red `X` or blue spinning arrows in the OneDrive system tray icon.
2. Common causes: file paths exceeding **400 characters**, unsupported characters (`# % * : < > ? / \ |`), or locked Excel files open by another editor.
3. Reset the OneDrive client without data loss:
   - **Windows:** Press `Win + R` and run `%localappdata%\Microsoft\OneDrive\onedrive.exe /reset`.
   - **macOS:** Quit OneDrive, run `/Applications/OneDrive.app/Contents/Resources/ResetOneDriveAppStandalone.command`, and sign back in.
4. Deleted SharePoint/OneDrive files can be self-restored from the **SharePoint Recycle Bin** for up to **93 days**.
