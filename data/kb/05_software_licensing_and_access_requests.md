# SOP-005: Software Licensing, Provisioning, and Access Requests

**Owner:** Enterprise Applications & IAM  
**Applies To:** SaaS Licensing, Developer Tools, Cloud Access, Endpoint Elevation  
**Last Reviewed:** 2026-10-22

## 1. Approved Software Catalog & Auto-Provisioning

### Self-Service (No Approval Required)
Available directly in **Microsoft Company Portal (Windows)** or **Jamf Self Service (macOS)**:
- Visual Studio Code, Git, Python, Node.js LTS, Docker Desktop (Engineering), Postman, 7-Zip, VLC, Zoom Basic, Slack, Chrome, Firefox.

### Paid License Catalog (Manager Approval Required)
Licenses are reclaimed automatically after **60 days of inactivity**:
- **Adobe Creative Cloud All Apps** ($59/mo) — requires manager approval + business justification; consider **Adobe Acrobat Pro** ($18/mo) if user only needs PDF editing.
- **Figma Organization Editor** — viewer seats are free via SSO; Editor seats require Design or Product manager approval.
- **JetBrains All Products Pack** — auto-approved for Engineering org; requires manager approval for other departments.
- **Zoom Pro / Large Meeting Add-on** — required for meetings longer than 40 minutes or over 100 attendees.
- **Salesforce / Tableau Creator / Power BI Pro** — requires department cost-center owner approval and data governance training completion.

### Unapproved / Third-Party Software Requests
Any software not listed in the approved catalog requires a **Vendor Security & Privacy Assessment** via the InfoSec intake form before installation. Help desk agents must NOT bypass software blocklists for unvetted tools.

## 2. Role-Based Access Control (RBAC) & Production Access

### Principle of Least Privilege
1. All access requests must specify: **target system**, **exact role/permission level**, **business justification**, and **duration** (permanent vs. time-bound).
2. **GitHub Organization / Repository Access:** Managed via Okta groups (`GH-Engineering`, `GH-Repo-<name>`). Repository admin access requires Engineering Manager approval.
3. **AWS / GCP / Production Database Access:**
   - Permanent standing write access to production is **prohibited**.
   - Engineers must request **Just-In-Time (JIT) elevated access** via Teleport / Okta Access Requests with peer approval (auto-expires after **4 hours**).
   - Non-production (dev/staging) read/write access requires Team Lead approval.

## 3. Local Administrator Elevation (Temporary Admin Rights)

Standard corporate endpoints operate without permanent local administrator privileges to mitigate ransomware and unauthorized software installation.
1. For one-off installer execution or driver updates, use **BeyondTrust Privilege Management** (Windows) or **Privileges.app** (macOS) for a **30-minute audited elevation window**.
2. Engineering roles requiring frequent local admin elevation may request the `Endpoint-JIT-Admin` Okta group with Director approval (renewed every 6 months).
3. Never share static local administrator passwords with end users.
