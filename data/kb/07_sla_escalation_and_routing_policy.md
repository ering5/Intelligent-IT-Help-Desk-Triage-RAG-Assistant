# SOP-007: SLA Targets, Priority Matrix, and Team Routing Policy

**Owner:** IT Service Management (ITSM)  
**Applies To:** Tier 1 Help Desk, Tier 2/3 Engineering Teams  
**Last Reviewed:** 2026-10-24

## 1. Priority Matrix & SLA Commitments

| Priority | Impact & Urgency Definition | First Response SLA | Target Resolution SLA | Escalation Channel |
| :--- | :--- | :--- | :--- | :--- |
| **P1 - Critical** | Active security breach, ransomware, phishing credential theft, company-wide/site-wide outage, production down, or executive blocker | **15 minutes** (24/7) | **4 hours** | PagerDuty + `#it-major-incidents` |
| **P2 - High** | Single-user complete work stoppage (laptop won't boot, locked out of SSO/VPN with urgent deadline, swollen battery, degraded floor Wi-Fi, MFA fatigue) | **1 hour** | **8 hours** | Team Slack channel + Lead notify |
| **P3 - Medium** | Partial degradation with workaround available (Outlook sync slow, secondary monitor issue, shared mailbox permission, software license request, printer setup) | **4 business hours** | **2 business days** | Standard Queue |
| **P4 - Low** | General how-to questions, ergonomic accessory requests, minor cosmetic bugs, scheduled future onboarding/offboarding changes | **1 business day** | **5 business days** | Standard Queue |

## 2. Ticket Categories & Support Team Routing Matrix

| Ticket Category | Primary Routing Team | Typical Scope |
| :--- | :--- | :--- |
| **Network & VPN** | `Network Engineering` | GlobalProtect VPN, CorpNet-5G Wi-Fi, office switches/ports, DNS, firewalls, internet outages |
| **Identity & Access** | `Identity & Access Management` | Okta SSO, MFA/YubiKey resets, AD password lockouts, RBAC/GitHub/AWS JIT access, onboarding |
| **Hardware & Endpoint** | `Endpoint & Workplace Support` | Windows/macOS crashes, BitLocker, Jamf/Intune, laptops, docks, monitors, batteries, printers |
| **Email & Collaboration** | `Collaboration & Productivity` | Outlook/Exchange, shared mailboxes, Microsoft Teams, Slack, OneDrive, SharePoint |
| **Software & Licensing** | `Enterprise Applications` | Paid SaaS licenses (Adobe, Figma, JetBrains, Salesforce, Zoom), app installs, temporary admin |
| **Security Incident** | `Security Operations Center` | Phishing clicks/reports, CrowdStrike EDR alerts, malware, lost/stolen devices, suspicious logins |

## 3. Escalation & Triage Quality Rules

1. **Tier 1 First-Contact Resolution Goal:** Resolve standard password resets, VPN reconnects, printer installs, and approved self-service installs at Tier 1 using the linked Knowledge Base SOP.
2. **Mandatory Ticket Hygiene Before Escalation:**
   - Include user's email, hostname/asset tag, OS version, exact error message/screenshot, and troubleshooting steps already attempted.
3. **Auto-Escalation Triggers:**
   - Any ticket mentioning **clicked phishing link, ransomware, malware, CrowdStrike alert, stolen laptop, or unauthorized login** must be immediately routed to **Security Operations Center** at **P1** or **P2**.
   - Any ticket approaching **75% of its Response or Resolution SLA** automatically alerts the team's on-call lead.
4. **After-Hours Coverage:**
   - P1 Critical incidents receive **24/7/365** on-call response.
   - P2–P4 tickets submitted outside business hours (Mon–Fri 08:00–18:00 local) begin SLA clock at the next business hour.
