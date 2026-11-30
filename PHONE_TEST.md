# Phone testing (Phase 1, task 1.7)

The microphone only works on **localhost or HTTPS** in Chrome. A plain LAN IP
(`http://192.168.x.x:8000`) will load the page but the mic will not work.
Pick one of the two options below.

## Option A — USB debugging (fastest, no tunnel)

1. Enable Developer options on the phone, then enable **USB debugging**.
2. Plug the phone into the machine that runs `docker compose up`.
3. On that machine:
   ```bash
   adb devices                 # confirm the phone is listed
   adb reverse tcp:8000 tcp:8000
   ```
4. On the phone, open **http://localhost:8000** in Chrome.
5. Keep the machine and `adb reverse` running while you test. If the phone
   reconnects (unplug/replug), re-run the `adb reverse` command.

## Option B — HTTPS tunnel (no USB, works over Wi-Fi)

Chrome allows the mic on any HTTPS origin, so run a public tunnel pointed at
port 8000:

```bash
# Cloudflare tunnel (no account needed):
cloudflared tunnel --url http://localhost:8000
# or ngrok:
ngrok http 8000
```

Copy the HTTPS URL the tool prints and open it in Chrome on the phone.
The tunnel URL is public — that is fine for the prototype, but do not run it
with real shop data.

## Checklist

Tick each item on the device (Chrome, English (India) language selected):

- [ ] Page loads, main screen visible
- [ ] Mic permission prompt appears on first tap; after **Allow**, the button turns red and pulses
- [ ] Speak “Ramesh ne do sau rupaye udhaar liye” — transcript shown, read-back spoken
- [ ] **Haan** button saves; card clears, “Likh liya.” is spoken, ledger updates
- [ ] **Nahi** button cancels; “Cancel kiya.” is spoken
- [ ] Say “haan” after a read-back — entry saves by voice
- [ ] Say “nahi” after a read-back — entry cancelled by voice
- [ ] “Ramesh ka kitna baaki hai” — balance is spoken
- [ ] “aaj ka total kitna hua” — daily total is spoken
- [ ] **Remind** opens WhatsApp (or a chooser) with the correct prefilled text
- [ ] Light mode looks right (paper background, teal mic)
- [ ] Dark mode looks right (system dark mode on; contrast acceptable)
- [ ] Rotate the phone: layout does not break, no horizontal scroll
- [ ] Mic permission **denied**: error message shown, button returns to idle, other features still work
- [ ] Airplane mode: recognition fails with a “Mic problem” message, no crash, buttons still work
- [ ] Noisy room (optional): recognition may degrade; confirm card still catches a bad parse

## Results

| Item | Pass / Fail | Notes |
|---|---|---|
| Page loads | | |
| Mic permission prompt | | |
| Entry recognised and read back | | |
| Haan button saves | | |
| Nahi button cancels | | |
| Voice “haan” saves | | |
| Voice “nahi” cancels | | |
| Balance query spoken | | |
| Daily total spoken | | |
| Remind opens WhatsApp | | |
| Light mode | | |
| Dark mode | | |
| Rotation | | |
| Mic denied handled | | |
| Airplane mode handled | | |
| Noisy room | | |
