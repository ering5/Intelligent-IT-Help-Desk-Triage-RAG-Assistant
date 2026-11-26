# SOP-006: Security Incidents, Phishing, and EDR Containment

**Owner:** Security Operations Center (SOC)  
**Applies To:** All IT Help Desk Staff & Employees  
**Last Reviewed:** 2026-10-25

## 1. Severity Classification & Immediate Escalation

Security events are treated with highest urgency. **Never** close a suspected security ticket without SOC sign-off.
- **P1 Critical (Immediate Page to SOC On-Call + `#sec-incident-bridge`):**
  - Active ransomware, malware execution, or CrowdStrike Falcon `Critical/High` detection.
  - Confirmed credential compromise (user entered corporate password/MFA on a phishing site).
  - Unauthorized production data exfiltration or mass deletion.
  - Lost or stolen **unencrypted** device or executive laptop containing sensitive data.
- **P2 High (Escalate to SOC within 30 minutes):**
  - Repeated unsolicited MFA push notifications (**MFA push fatigue / bombing**).
  - Suspicious impossible-travel login alert or unrecognized OAuth app grant.
  - Lost or stolen **encrypted** corporate laptop or managed mobile phone.

## 2. Suspected Phishing Email Handling

### If the User Only Received / Viewed the Email (No Click, No Credentials Entered)
1. Instruct the user to click the **Report Phish** button in Outlook (automatically forwards headers/EML to `soc-phishing@corp.example.com` and deletes from inbox).
2. Remind the user not to forward the email as an attachment to colleagues.
3. Log under `Security` -> **P3 Medium** (or **P2 High** if multiple employees report the same targeted campaign).

### If the User Clicked a Link, Downloaded a File, or Entered Credentials
1. **Treat immediately as P1 Critical** and route to **Security Operations Center (SOC)**.
2. **Revoke all active sessions** in Okta (`Clear User Sessions`) and **force an immediate password reset**.
3. Reset MFA factors if the phishing page prompted for an OTP or Okta push.
4. Network-contain the endpoint in **CrowdStrike Falcon Console (`Contain Host`)** if an executable, macro document, or archive (`.zip`, `.iso`, `.lnk`) was opened.
5. Do NOT wipe or reboot the machine before SOC captures volatile forensics unless instructed by the Incident Commander.

## 3. CrowdStrike Falcon EDR Alerts & Malware Containment

1. Verify the hostname, logged-in user, detection timestamp, and process tree in CrowdStrike Falcon.
2. If CrowdStrike flags ransomware behavior, credential dumping (`lsass.exe`), or unauthorized PowerShell/C2 beacon:
   - Immediately click **Network Contain** in CrowdStrike (blocks all network traffic except Falcon cloud telemetry).
   - Instruct the user to keep the laptop powered on and disconnect any external USB drives.
   - Escalate as **P1 Critical** to SOC.
3. **False Positives (Developer Builds):** Unsigned internal scripts occasionally trigger ML heuristics. Do NOT disable CrowdStrike sensor; submit the SHA-256 hash to SOC for allowlist review.

## 4. Lost or Stolen Corporate Device Protocol

1. Confirm time and location of loss, whether the device was locked, and whether a police report was filed.
2. Immediately execute:
   - **Okta:** Suspend user sessions and revoke device trust certificates.
   - **Intune (Windows) / Jamf (macOS):** Issue remote **Lock** and **Wipe** command (retains BitLocker/FileVault encryption verification log for compliance).
   - **Mobile (iOS/Android):** Wipe corporate container / MDM profile via Intune.
3. Notify **Security Operations Center (SOC)** and **Endpoint & Workplace Support** to provision a replacement device.
