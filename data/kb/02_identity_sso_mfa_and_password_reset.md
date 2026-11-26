# SOP-002: Identity, Okta SSO, MFA, and Password Reset

**Owner:** Identity & Access Management (IAM)  
**Applies To:** All Employees, Contractors, Service Accounts  
**Last Reviewed:** 2026-10-20

## 1. Self-Service Password Reset (SSPR) and Lockouts

### Password Complexity & Rotation Policy
- Minimum length: **14 characters** (passphrases recommended).
- Must contain at least 3 of 4 character classes (uppercase, lowercase, digit, symbol).
- Cannot reuse any of the last **12 passwords**.
- Lockout threshold: **5 consecutive failed attempts** locks the account for **15 minutes** automatically.

### Unlocking or Resetting a Password
1. Direct the user to `https://sso.corp.example.com/reset` for Self-Service Password Reset using their registered MFA factor.
2. If the user cannot complete SSPR, the help desk technician MUST verify caller identity before unlocking or resetting:
   - Require **live video verification** (Zoom/Teams) showing government-issued photo ID **OR** direct manager verbal/Slack confirmation in `#iam-verifications` plus employee ID and start date.
   - **Never** send temporary passwords via personal email or unverified SMS.
3. Issue a one-time temporary password valid for 4 hours with "Force change at next sign-in" enabled.
4. For macOS users whose FileVault/login keychain becomes out of sync after a remote password reset, instruct them to update the login keychain via **Jamf Connect -> Sync Password**.

## 2. MFA Enrollment, New Phone, and Lost Device Reset

### Supported MFA Factors
- **Primary (Required):** Okta Verify (FastPass / Number Challenge) or FIDO2 Hardware Key (YubiKey 5).
- **Deprecated:** SMS OTP is disabled for engineering, finance, and admin roles due to SIM-swapping risk.

### Re-enrolling MFA on a New Phone
1. Verify user identity using the mandatory live video + photo ID check (or manager confirmation).
2. In Okta Admin Console -> `Directory -> People -> [User] -> More Actions -> Reset Multifactor`.
3. Select only the replaced factor (e.g., Okta Verify) unless the device was lost/stolen, in which case reset **all** factors and revoke active sessions (`Clear User Sessions`).
4. Guide the user to sign in to `https://sso.corp.example.com` and scan the new QR code in Okta Verify.
5. If a YubiKey is lost, immediately deactivate the serial number in Okta and order a replacement via **Endpoint & Workplace Support**.

## 3. SSO Application Assignment & SAML Errors

- **`403 App Not Assigned` in Okta:** The user lacks the security group for the target SaaS app. Check `SOP-005` for manager approval requirements, then add the user to the corresponding Okta group (`APP-<AppName>-Users`).
- **`SAML Assertion Invalid / Clock Skew`:** Verify system time sync (`w32tm /resync` on Windows or `System Settings -> General -> Date & Time -> Set automatically` on macOS) and clear browser cookies for `*.okta.com`.
- **Contractor Account Expiration:** Contractor accounts expire automatically on their contract end date. Extensions require an HR/Workday contract update; IAM cannot manually override expired contractor end dates without Workday approval.
