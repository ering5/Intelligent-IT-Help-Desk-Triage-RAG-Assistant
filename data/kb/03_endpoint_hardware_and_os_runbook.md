# SOP-003: Endpoint Hardware, OS, and Peripheral Runbook

**Owner:** Endpoint & Workplace Support  
**Applies To:** Corporate Windows 11 Laptops (Dell Latitude / ThinkPad) & macOS (MacBook Pro)  
**Last Reviewed:** 2026-10-12

## 1. Windows 11 BitLocker Recovery & BSOD

### BitLocker Recovery Key Prompt
BitLocker recovery prompts commonly occur after BIOS/TPM firmware updates or docking station changes:
1. Confirm the user's identity and obtain the **Key ID** (first 8 characters) displayed on the blue BitLocker screen.
2. Retrieve the 48-digit recovery key from **Microsoft Intune -> Devices -> Windows -> [Device] -> Recovery keys**.
3. Read the 48-digit key to the user; once booted into Windows, run **Dell Command Update / Lenovo Vantage** to finish pending TPM firmware updates so the prompt does not recur.

### Blue Screen of Death (BSOD) / Repeated Crashes
1. Capture the Stop Code (e.g., `CRITICAL_PROCESS_DIED`, `VIDEO_TDR_FAILURE`, `DRIVER_IRQL_NOT_LESS_OR_EQUAL`).
2. Boot into Safe Mode if unable to reach desktop; collect minidumps from `C:\Windows\Minidump\`.
3. Run system file integrity checks:
   - `sfc /scannow`
   - `DISM /Online /Cleanup-Image /RestoreHealth`
4. Update graphics and Thunderbolt dock drivers. If crashes happen more than twice in 48 hours or SMART diagnostics report SSD failure, issue a **loaner laptop** immediately and initiate hardware RMA.

## 2. macOS Troubleshooting & Jamf MDM

### Jamf MDM Sync / Missing Corporate Apps
1. Open Terminal and run `sudo jamf recon && sudo jamf policy`.
2. If Jamf reports an expired MDM profile, open **Self Service -> Renew MDM Profile** or escalate to Endpoint Engineering.

### Slow Performance / High CPU or Fan Noise
1. Open Activity Monitor and identify processes exceeding 100% CPU (common culprits: runaway Docker containers, Spotlight re-indexing `mds_stores`, Chrome tabs).
2. Ensure macOS has at least **15% free disk space**; APFS snapshots and Xcode/Docker caches frequently exhaust storage.
3. Reset SMC (Intel Macs) or perform a full shut down for 30 seconds (Apple Silicon).

## 3. Docking Stations, External Monitors & Audio

1. Unplug power from the USB-C/Thunderbolt dock for **30 seconds** (power-cycle reset).
2. Verify the dock cable is plugged into a **Thunderbolt-capable USB-C port** (marked with a lightning icon), not a data-only port.
3. For flickering or undetected dual 4K displays, install the latest **DisplayLink Manager** (macOS) or dock firmware update via Company Portal / Self Service.
4. For Bluetooth headset microphone issues in Teams/Zoom, switch audio input to the headset's hands-free profile or test with a wired USB-C headset to isolate Bluetooth interference.

## 4. Hardware Replacement, Battery Swelling & Loaner Policy

- **Swollen Battery (SAFETY HAZARD):** Instruct the user to **immediately stop using and unplug the laptop**, do NOT ship via standard courier, and place it on a non-flammable surface. Log as **P2 High** for same-day loaner replacement and hazmat battery disposal.
- **Standard Refresh Cycle:** Laptops are eligible for refresh after **36 months**.
- **Loaner Pool:** On-site offices maintain pre-imaged Windows/Mac loaners at the IT Genius Bar; remote employees receive overnight FedEx Priority replacement once the ticket is approved.

## 5. Corporate Printers (PaperCut Follow-Me Printing)

1. Install the `Corp-FollowMe` queue via **Company Portal (Windows)** or **Self Service -> Printers (macOS)**.
2. Users release print jobs at any office MFP by tapping their employee badge on the card reader.
3. If a print job stays stuck in `Paused` or `Hold for Authentication`, clear stored Kerberos credentials and re-submit the job while connected to `CorpNet-5G`.
