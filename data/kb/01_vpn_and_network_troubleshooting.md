# SOP-001: VPN and Corporate Network Troubleshooting

**Owner:** Network Engineering  
**Applies To:** Remote & On-Site Employees (Windows 11, macOS)  
**Last Reviewed:** 2026-10-15

## 1. GlobalProtect VPN Connection Failures

### Error 691 / Authentication Failed
When a user receives `Error 691` or `Authentication failed` while connecting to `vpn.corp.example.com`:
1. Verify the user's Okta SSO account is not locked or expired in the Okta Admin Console.
2. Confirm the user approved the Okta Verify MFA push notification within 60 seconds.
3. Have the user sign out of GlobalProtect (`Settings -> Sign Out`), clear cached credentials, and re-authenticate.
4. Check if the user recently changed their Active Directory password; wait 5 minutes for LDAP sync before retrying.

### Error 809 / Gateway Unreachable or Timeout
When the VPN client hangs at `Connecting...` or returns `Error 809: Gateway unreachable`:
1. Ask the user to confirm general internet connectivity by loading `https://status.corp.example.com`.
2. Verify UDP port 4501 and TCP port 443 are not blocked by hotel, airport, or home router firewalls.
3. Switch GlobalProtect portal from **Auto** to the nearest regional gateway (`us-east-gw`, `us-west-gw`, or `eu-central-gw`).
4. If on public Wi-Fi with a captive portal, open a browser first and complete captive-portal login before starting VPN.

### Split-Tunnel DNS Resolution Issues
If VPN connects successfully but internal sites (`*.corp.internal`, Jira, GitLab) fail to resolve:
1. Flush the local DNS cache:
   - **Windows (PowerShell as Admin):** `ipconfig /flushdns; Clear-DnsClientCache`
   - **macOS (Terminal):** `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`
2. Verify the virtual adapter received corporate DNS servers `10.10.0.53` and `10.10.0.54`.
3. Disable browser "DNS over HTTPS" (Secure DNS) temporarily if it bypasses split-tunnel corporate DNS rules.
4. Reconnect GlobalProtect and verify resolution with `nslookup intranet.corp.internal`.

### Client Certificate Expired
If logs show `Certificate validation failed` or `Client cert expired`:
- **Windows:** Open PowerShell and run `gpupdate /force`, then reboot to renew the machine certificate from Enterprise CA.
- **macOS:** Run `sudo jamf policy -event renew-vpn-cert` from Terminal or trigger **Self Service -> Renew Corporate Certificates**.

## 2. Corporate Wi-Fi (`CorpNet-5G`) Troubleshooting

`CorpNet-5G` uses **802.1X EAP-TLS** certificate authentication. Do not instruct users to connect personal devices to `CorpNet-5G`; personal devices must use `CorpGuest` (daily voucher via Reception portal).

1. Forget `CorpNet-5G` in OS Wi-Fi settings and reconnect to force a fresh EAP-TLS handshake.
2. Confirm device compliance in Intune (Windows) or Jamf (macOS); non-compliant endpoints are automatically quarantined to VLAN 999 (remediation only).
3. If multiple users on the same floor experience drops or DHCP lease failures (`169.254.x.x` APIPA address), escalate immediately as **P2 High** (or **P1 Critical** if an entire office floor/building is offline) to **Network Engineering** with the nearest Access Point ID printed on the ceiling label.

## 3. Wired Ethernet & Office Port Activation

1. Test with a known-good Cat6 patch cable and check link lights on the wall jack.
2. Record the wall jack label (e.g., `FL3-SW04-P19`) and device MAC address.
3. Submit a port enable / VLAN assignment request to **Network Engineering** (standard SLA: 8 business hours for P3).
