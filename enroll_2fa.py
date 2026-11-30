"""Set up two-step verification for a panel user (run by `sudo adminpanel-setup` and `sudo adminpanel-setup 2fa`).

Since 6.64.1: one QR code for up to three tries, so the entry scanned first stays the right one (before, every try
showed a new code, and the app filled up with entries of which only the newest worked). When a code is wrong it says
why when it can tell: the code belongs to the account's old entry, or this server's clock is off (codes depend on the
time; check with `timedatectl`). Nothing is saved until a code from the new entry is right; the old entry keeps
working until then."""
import json, sys, time
import pyotp, qrcode

from paths import USERS_FILE as USERS
TRIES = 3
users = json.loads(USERS.read_text())

name = input("Username: ").strip()
if name not in users:
    sys.exit("No such user")

rec = users[name]
if isinstance(rec, str):          # old format: just the hash
    rec = {"hash": rec}
old = rec.get("totp") if isinstance(rec.get("totp"), str) else None

secret = pyotp.random_base32()
totp = pyotp.TOTP(secret)
uri = totp.provisioning_uri(name=name, issuer_name="AdminPanel")

qr = qrcode.QRCode()
qr.add_data(uri)
qr.print_ascii(invert=True)
print("Can't scan? Enter this key manually:", secret)
if old:
    print("This adds a NEW entry in your app (it may have the same name as the old one). Use the code of the newest one.")


def why(code):
    """A hint for a wrong code, or ""."""
    if not (code.isdigit() and len(code) == 6):
        return "Type the 6 digits only."
    if old and pyotp.TOTP(old).verify(code, valid_window=1):
        return "That code is from your OLD AdminPanel entry. Use the entry you just added (the newest one)."
    now = time.time()
    for step in range(2, 61):                     # up to 30 minutes either way
        for sign in (1, -1):
            if totp.verify(code, for_time=now + sign * step * 30):
                mins = step * 30 / 60
                side = "behind" if sign > 0 else "ahead of"
                return (f"The code is right for a time about {mins:.0f} minute(s) away: this server's clock is {side} your phone's. "
                        "Codes depend on the time. Check with: timedatectl   (it should say 'System clock synchronized: yes'). "
                        "To fix: sudo timedatectl set-ntp true")
    return "Check that you used the entry you just added, and that this server's clock and your phone's agree (timedatectl)."


for attempt in range(1, TRIES + 1):
    code = input("Enter the 6-digit code from your app: ").strip().replace(" ", "")
    if totp.verify(code, valid_window=1):
        break
    print("Wrong code, nothing saved.", why(code))
    if attempt < TRIES:
        print(f"Try again with the same entry ({attempt} of {TRIES}); a new code shows every 30 seconds.")
else:
    sys.exit("Two-step verification was not changed." + (" Your old entry still works." if old else ""))

rec["totp"] = secret
users[name] = rec
USERS.write_text(json.dumps(users, indent=2))
USERS.chmod(0o600)
print("2FA enabled for", name + (". You can delete the older AdminPanel entries for this account from your app." if old else ""))
